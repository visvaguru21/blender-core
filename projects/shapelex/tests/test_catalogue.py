import base64
import gzip
import json
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import re
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_catalog  # noqa: E402
from build_catalog import curve_geometry, merge_review_state, shape2d_markup  # noqa: E402


class CatalogueBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_catalog.py")], cwd=ROOT, check=True, capture_output=True, text=True)
        cls.catalogue = json.loads((ROOT / "public" / "data" / "catalogue.json").read_text())
        cls.entries = cls.catalogue["entries"]
        conceptual={'curve','dimension-gdt','view','topology','continuity','locking'}
        cls.expected_cad={e['id'] for e in cls.entries if e['category'] not in conceptual or e['id']=='helix'}
        cls.expected_vector={e['id'] for e in cls.entries}-cls.expected_cad

    def test_category_batch_size_codes_and_full_taxonomy_counts(self):
        source = yaml.safe_load((ROOT / 'content/entries.yaml').read_text())
        taxonomy = yaml.safe_load((ROOT / 'content/categories.yaml').read_text())
        self.assertEqual(len(self.entries), len(source))
        self.assertEqual({entry['id'] for entry in self.entries}, {entry['id'] for entry in source})
        self.assertEqual(len({entry['code'] for entry in self.entries}), len(source))
        self.assertEqual(len(self.catalogue['categories']), len(taxonomy))
        for category in self.catalogue['categories']:
            expected = sum(entry['category'] == category['id'] or category['id'] in entry.get('relatedCategories', []) for entry in source)
            self.assertEqual(category['count'], expected, category['id'])

    def test_each_entry_has_one_well_formed_named_plate_and_dimensions(self):
        for entry in self.entries:
            path = ROOT / "public" / "plates" / f"{entry['id']}.svg"
            self.assertTrue(path.is_file(), entry["id"])
            root = ET.parse(path).getroot()
            self.assertEqual(root.attrib.get("viewBox"), "0 0 1600 1200")
            self.assertIn(entry["name"].upper(), "".join(root.itertext()))
            self.assertTrue(entry["sampleDims"], entry["id"])
            self.assertIn("MECHANISM REFERENCE" if entry["category"] == "locking" else "SAMPLE DIMENSIONS", "".join(root.itertext()))
        self.assertEqual(len(list((ROOT / "public" / "plates").glob("*.svg"))), len(self.entries))

    def test_every_master_uses_the_plan_footer_and_unitless_main_dimensions(self):
        for entry in self.entries:
            root = ET.parse(ROOT / 'public/plates' / f"{entry['id']}.svg").getroot()
            titles = [element for element in root.iter() if element.attrib.get('class') == 'title']
            self.assertEqual(len(titles), 1, entry['id'])
            self.assertEqual(titles[0].text, entry['name'].upper())
            self.assertEqual((titles[0].attrib['x'], titles[0].attrib['y']), ('48', '1048'))
            self.assertIn('Schematic · not to scale' if entry['category'] == 'locking' else 'Sample dimensions in mm — illustrative', ''.join(root.itertext()))
            dimensions = [element.text or '' for element in root.iter() if element.attrib.get('class') == 'dim-callout']
            self.assertLessEqual(len(dimensions), 5, entry['id'])
            self.assertTrue(all(' mm' not in label for label in dimensions), entry['id'])
            if entry.get('cadModel'):
                markers = [element for element in root.iter() if element.attrib.get('id') == 'dim-arrow']
                self.assertEqual(len(markers), 1)
                self.assertEqual(markers[0].attrib.get('markerUnits'), 'userSpaceOnUse')
                self.assertEqual(markers[0].attrib.get('markerWidth'), '14')

    def test_feature_label_spacing_uses_actual_bundled_font_widths(self):
        self.assertGreater(build_catalog.annotation_width('WWW', 'feature-label'), 60)
        self.assertLess(build_catalog.annotation_width('III', 'feature-label'), 30)
        self.assertAlmostEqual(build_catalog.annotation_width('111', 'dim-callout'),
                               build_catalog.annotation_width('WWW', 'dim-callout'), delta=.01)

    def test_draft_plates_are_marked_and_coverage_report_is_honest(self):
        coverage = json.loads((ROOT / "public" / "data" / "plate-coverage.json").read_text())
        self.assertEqual(coverage["entryCount"], len(self.entries))
        self.assertEqual(sum(coverage["counts"].values()), len(self.entries))
        self.assertEqual(coverage["draftCount"], sum(entry.get("contentStatus") == "draft-imported" for entry in self.entries))
        self.assertEqual(coverage["counts"]["measured-cad-render"], len(self.expected_cad))
        self.assertEqual({e["id"] for e in self.entries if e.get("cadModel")},self.expected_cad)
        self.assertEqual(coverage["counts"]["procedural-schematic"],sum(e["category"]!="locking" for e in self.entries if e["id"] in self.expected_vector))
        self.assertNotIn("generic-schematic", coverage["counts"])
        self.assertEqual(coverage["anchoredDimensionExamples"], ["bezel", "counterbore", "fillet", "stadium"])
        envelope_ids = {record["id"] for record in coverage["measuredEnvelopeDimensionPlates"]}
        self.assertGreaterEqual(len(envelope_ids), 125)
        self.assertTrue({"frustum", "stadium", "taper", "trapezoid"}.issubset(envelope_ids))
        self.assertTrue(coverage["overlayTextCollisionChecks"]["passed"])
        self.assertEqual(coverage["overlayTextCollisionChecks"]["entriesChecked"], len(self.expected_cad))
        self.assertEqual(len(coverage["cadDimensionCalloutPlates"]), len(self.expected_cad))
        self.assertFalse(coverage["overlayTextCollisionChecks"]["overlaps"])
        self.assertFalse(coverage["overlayTextCollisionChecks"]["geometryOverlaps"])
        self.assertIn("silhouette mask", coverage["overlayTextCollisionChecks"]["scope"])
        self.assertIn("dimension lines are sampled", coverage["overlayTextCollisionChecks"]["scope"])
        self.assertTrue(coverage["layoutTextChecks"]["passed"])
        self.assertLessEqual(coverage["layoutTextChecks"]["maxSampleDimensionLines"], 2)
        self.assertLessEqual(coverage["layoutTextChecks"]["maxDefinitionLines"], 2)
        for entry in self.entries:
            if entry.get("contentStatus") == "draft-imported":
                svg = (ROOT / "public" / "plates" / f"{entry['id']}.svg").read_text()
                expected_note = "DRAFT · CONTENT REVIEW PENDING" if entry["illustrationStatus"] == "measured-cad-render" else "DRAFT SCHEMATIC · NOT MEASURED CAD"
                self.assertIn(expected_note, svg, entry["id"])
                if entry["illustrationStatus"] == "measured-cad-render":
                    self.assertNotIn("NOT MEASURED CAD", svg, entry["id"])
                self.assertIn(entry["illustrationStatus"], {"measured-cad-render", "procedural-schematic", "feature-schematic", "generic-schematic", "mechanism-schematic"})

    def test_imported_visual_families_get_distinct_schematic_primitives(self):
        source = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
        by_id = {entry["id"]: entry for entry in source}
        cases = {
            "diamond-knurl": "clip-path=\"url(#texture-diamond-knurl)\"",
            "bolt-circle": "r=\"7\" fill=\"#ff7a1a\"",
            "hex-head-bolt": "stroke-width=\"4\"",
            "through-dovetail-joint": "fill=\"#ff7a1a\"",
            "countersink-symbol": "⌀20⌵90°",
            "crown-molding": "stroke-width=\"5\"",
            "stepped-hole": "stroke-width=\"5\"",
            "compression-spring": "stroke-width=\"8\"",
            "z-section": "stroke-width=\"5\"",
        }
        for entry_id, expected in cases.items():
            entry = by_id[entry_id]
            self.assertIn(expected, build_catalog.shape_markup(entry), entry_id)

    def test_plan_example_cad_plates_have_projected_named_dimensions(self):
        expected = {
            "bezel": ("BEZEL", "60", "35", "2", "1.5"),
            "counterbore": ("COUNTERBORE", "⌀6.6 THRU", "⌴ ⌀11 ↧6.5", "60", "40", "12"),
            "fillet": ("FILLET", "R6", "60", "40", "20"),
            "stadium": ("STADIUM", "40", "16", "R8"),
        }
        for entry_id, labels in expected.items():
            anchors = json.loads((ROOT / "pipeline" / "output" / "geometry" / entry_id / "render" / "anchors.json").read_text())
            self.assertTrue(anchors["namedProjectedAnchors"], entry_id)
            svg = ET.parse(ROOT / "public" / "plates" / f"{entry_id}.svg").getroot()
            text = " ".join(svg.itertext())
            for label in labels:
                self.assertIn(label, text, entry_id)

    def test_construction_operation_units_are_displayed_clearly(self):
        source = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
        entry = next(item for item in source if item["id"] == "sweep")
        angle = next(item for item in entry["sampleDims"] if item["label"] == "Sweep angle")
        self.assertEqual(angle["unit"], "deg")
        svg = (ROOT / "public" / "plates" / "sweep.svg").read_text()
        self.assertIn("Sweep angle 120 °", svg)
        tapered = next(item for item in source if item["id"] == "tapered-extrusion")
        taper_angle = next(item for item in tapered["sampleDims"] if item["label"] == "Taper angle")
        self.assertEqual(taper_angle["unit"], "deg")
        self.assertIn("Taper angle 8 °", (ROOT / "public" / "plates" / "tapered-extrusion.svg").read_text())
        helix = next(item for item in source if item["id"] == "helical-sweep")
        turns = next(item for item in helix["sampleDims"] if item["label"] == "Turns")
        self.assertEqual(turns["unit"], "none")
        self.assertIn("Turns 3", (ROOT / "public" / "plates" / "helical-sweep.svg").read_text())

    def test_measured_cad_bbox_dimensions_have_projected_axis_endpoints(self):
        manifest = json.loads((ROOT / "pipeline" / "output" / "geometry" / "manifest.json").read_text())
        geometry_by_id = {record["id"]: record for record in manifest["entries"]}
        for record in manifest["renders"]:
            anchor_path = ROOT / "pipeline" / "output" / "geometry" / record["id"] / "render" / "anchors.json"
            anchors = json.loads(anchor_path.read_text())
            projected = anchors["projectedBoundingDimensions"]
            bounds = geometry_by_id[record["id"]]["brepBoundsMm"]
            axes = "xy" if geometry_by_id[record["id"]].get("category") in {"section", "shape-2d"} else "xyz"
            self.assertEqual(set(projected), set(axes), record["id"])
            for axis_index, axis_name in enumerate(axes):
                self.assertIn(axis_name, projected, record["id"])
                axis = projected[axis_name]
                self.assertEqual(set(axis), {"start", "end", "spanMm"})
                self.assertAlmostEqual(axis["spanMm"], bounds[1][axis_index] - bounds[0][axis_index], delta=0.01)
                self.assertEqual(len(axis["start"]["worldMm"]), 3)
                self.assertEqual(len(axis["end"]["worldMm"]), 3)

    def test_every_measured_render_has_a_nonempty_transparent_silhouette_mask(self):
        manifest = json.loads((ROOT / "pipeline" / "output" / "geometry" / "manifest.json").read_text())
        self.assertEqual({r["id"] for r in manifest["renders"]},self.expected_cad)
        self.assertEqual(manifest["renderSettings"]["passes"], ["beauty", "lineart", "depth", "mask"])
        auxiliary_checks = [record["auxiliaryPassChecks"] for record in manifest["renders"]]
        mask_ious = [check.get("blenderMaskIoU", check.get("beautyMaskIoU", 0)) for check in auxiliary_checks]
        self.assertTrue(all(iou >= 0.84 for iou in mask_ious))
        self.assertGreaterEqual(sum(mask_ious) / len(mask_ious), 0.96)
        geometry = {record["id"]: record for record in manifest["entries"]}
        for record, check in zip(manifest["renders"], auxiliary_checks):
            # Flat stock end faces are at one depth, with black background.
            if geometry[record["id"]].get("category") in {"section", "shape-2d"}:
                self.assertEqual(check["depthGrayscaleLevels"], 2, record["id"])
            else:
                self.assertGreaterEqual(check["depthGrayscaleLevels"], 32, record["id"])
            self.assertGreater(check["lineInkRatio"], 0, record["id"])
        for record in manifest["renders"]:
            mask_path = ROOT / "pipeline" / "output" / "geometry" / record["id"] / record["mask"]
            self.assertTrue(mask_path.is_file(), record["id"])
            with Image.open(mask_path) as image:
                self.assertEqual(image.size, (800, 600), record["id"])
                alpha = image.convert("RGBA").getchannel("A")
                bounds = alpha.getbbox()
                self.assertIsNotNone(bounds, record["id"])
                self.assertLess(bounds[0], image.width, record["id"])
                self.assertEqual(alpha.getextrema(), (0, 255), record["id"])
            for pass_name in ("lineart", "depth"):
                pass_path = ROOT / "pipeline" / "output" / "geometry" / record["id"] / record[pass_name]
                self.assertTrue(pass_path.is_file(), f"{record['id']}: missing {pass_name} pass")
                with Image.open(pass_path) as image:
                    self.assertEqual(image.size, (800, 600), record["id"])
                    extrema = image.convert("L").getextrema()
                    if pass_name == "lineart":
                        self.assertLess(extrema[0], 100, f"{record['id']}: missing line-art strokes")
                        self.assertGreater(extrema[1], 240, f"{record['id']}: missing white drawing field")
                    else:
                        self.assertGreater(extrema[1] - extrema[0], 100, f"{record['id']}: blank depth pass")

    def test_measured_plates_embed_compact_webp_and_offline_cache_stays_with_plates(self):
        measured = next(entry for entry in self.entries if entry.get("cadModel"))
        root = ET.parse(ROOT / "public" / "plates" / f"{measured['id']}.svg").getroot()
        image = next(element for element in root.iter() if element.tag.endswith("image"))
        data_uri = image.attrib["href"]
        self.assertTrue(data_uri.startswith("data:image/webp;base64,"))
        image_bytes = base64.b64decode(data_uri.partition(",")[2])
        self.assertEqual(image_bytes[:4], b"RIFF")
        self.assertEqual(image_bytes[8:12], b"WEBP")
        plate_bytes = sum(path.stat().st_size for path in (ROOT / "public" / "plates").glob("*.svg"))
        # Delivery scales with the completed catalogue, with tighter vector
        # limits and per-plate caps so aggregate growth cannot mask outliers.
        groups = {"cad": [], "vector": []}
        for entry in self.entries:
            path = ROOT / "public/plates" / f"{entry['id']}.svg"
            scene = len(re.sub(r'@font-face\{[^}]+\}', '', path.read_text()).encode())
            group = "cad" if entry.get("cadModel") else "vector"
            groups[group].append(scene)
            self.assertLessEqual(scene, (96 if group == "cad" else 24)*1024, entry["id"])
        for group, values in groups.items():
            self.assertLessEqual(sum(values)/len(values), (24 if group == "cad" else 8)*1024, group)
        scene_bytes = sum(map(sum, groups.values()))
        self.assertLess(plate_bytes - scene_bytes, 80 * 1024 * 1024)
        # Threaded CAD thumbnails are the largest plates: their compact mesh
        # preview and used-glyph font subsets stay below the half-MiB ceiling.
        self.assertLess(max(path.stat().st_size for path in (ROOT / "public/plates").glob("*.svg")), 512 * 1024)
        service_worker = (ROOT / "service-worker.js").read_text()
        self.assertNotIn("cadModel.file", service_worker)
        index = (ROOT / "index.html").read_text()
        self.assertIn('href="#main-content"', index)
        self.assertIn('id="main-content" class="content" tabindex="-1"', index)
        self.assertRegex(index, r"style-src 'self' 'unsafe-inline'")
        self.assertIn('<kbd aria-hidden="true">/</kbd>', index)
        self.assertIn('<span class="foot-icon" aria-hidden="true">✳</span>', index)

    def test_catalogue_json_is_gzipped_deterministically_for_fast_local_delivery(self):
        source = (ROOT / "public" / "data" / "catalogue.json").read_bytes()
        compressed_path = ROOT / "public" / "data" / "catalogue.json.gz"
        first = compressed_path.read_bytes()
        self.assertEqual(gzip.decompress(first), source)
        self.assertLess(len(first), len(source) // 5)
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_catalog.py")], cwd=ROOT, check=True, capture_output=True, text=True)
        self.assertEqual(compressed_path.read_bytes(), first)

    def test_full_2d_shape_batch_has_distinct_plates_and_printed_dimensions(self):
        entries = [entry for entry in self.entries if entry["category"] == "shape-2d"]
        self.assertEqual(len(entries), 60)
        drawings = []
        for entry in entries:
            markup = shape2d_markup(entry)
            self.assertIn("class=\"dim\"", markup, entry["id"])
            self.assertIn(str(entry["sampleDims"][0]["value"]), markup, entry["id"])
            drawings.append(markup.split("</g>", 1)[0])
        self.assertGreaterEqual(len(set(drawings)), 55)

    def test_full_curve_plan_batch_has_non_placeholder_vectors(self):
        source = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
        entries = [entry for entry in source if entry["category"] == "curve"]
        self.assertEqual(len(entries), 33)  # the plan has 32 rows plus the MVP spiral
        paths = []
        for entry in entries:
            path, _extras = curve_geometry(entry)
            self.assertTrue(path.startswith("M"), entry["id"])
            self.assertGreater(len(path), 15, entry["id"])
            self.assertNotEqual(path, "M290 285 A120 120 0 0 1 490 285", entry["id"])
            paths.append(path)
        self.assertGreaterEqual(len(set(paths)), 30)

    def test_search_terms_are_in_the_authored_records(self):
        by_id = {entry["id"]: entry for entry in self.entries}
        self.assertIn("basil", by_id["bevel"]["misspellings"])
        self.assertIn("basil", by_id["bezel"]["misspellings"])
        self.assertIn("press pull", by_id["face-offset"]["hiddenAliases"])
        self.assertIn("solidify", by_id["thicken"]["hiddenAliases"])

    def test_master_catalogue_import_is_audited_and_drafts_cannot_claim_cad(self):
        audit = yaml.safe_load((ROOT / "content" / "master-catalogue-import.json").read_text())
        self.assertEqual(audit["planMasterRows"], 1163)
        self.assertEqual(audit["draftRowsImported"], 1010)
        self.assertEqual(audit["authoredTermsOutsideMasterList"], 10)
        self.assertEqual(audit["totalEntries"], 1173)
        self.assertEqual(len(audit["rowsBySectionCode"]), 37)
        drafts = [entry for entry in yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
                  if entry.get("contentStatus") == "draft-imported"]
        self.assertEqual(len(drafts), audit["draftRowsImported"] + sum(entry["category"] == "locking" for entry in drafts))
        self.assertTrue(all(entry["variant"].startswith("draft-") for entry in drafts))

    def test_all_curve_vectors_respond_to_every_sample_dimension(self):
        source = {entry["id"]: entry for entry in yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())}
        entries = [entry for entry in source.values() if entry.get("family") == "curve"]
        self.assertEqual(len(entries), 33)
        for entry in entries:
            entry_id = entry["id"]
            path, _markers = curve_geometry(entry)
            self.assertTrue(path.startswith("M"), entry_id)
            self.assertGreater(len(path), 15, entry_id)
            for index, dim in enumerate(entry["sampleDims"]):
                changed = {**entry, "sampleDims": [dict(item) for item in entry["sampleDims"]]}
                value = float(changed["sampleDims"][index]["value"])
                # Counts must advance by one so integer conversion changes the fixture.
                changed["sampleDims"][index]["value"] = value + 1 if "point" in dim["label"].casefold() else value * 1.2
                self.assertNotEqual(curve_geometry(changed), curve_geometry(entry),
                                    f"{entry_id} ignores sample dimension {dim['label']}")

    def test_only_independently_checked_cad_models_receive_download_links(self):
        manifest = json.loads((ROOT / "pipeline" / "output" / "geometry" / "manifest.json").read_text())
        measured_ids = {item["id"] for item in manifest["entries"]
                        if item["brepValid"] and (item["stlWatertight"] or item.get("geometryKind") == "open-surface")}
        linked = {entry["id"] for entry in self.entries if entry.get("cadModel")}
        self.assertEqual(linked, measured_ids)
        self.assertEqual(len(linked), manifest["supportedCount"])
        for entry in self.entries:
            if entry["id"] in linked:
                self.assertTrue((ROOT / "public" / entry["cadModel"]["file"]).is_file(), entry["id"])
                plate = (ROOT / "public" / "plates" / f"{entry['id']}.svg").read_text()
                if entry.get("geometryRender"):
                    self.assertIn("data:image/webp;base64,", plate)
                    if entry["cadModel"].get("geometryKind") == "open-surface":
                        self.assertIn("area and bounds pass", plate)
                    else:
                        self.assertIn("mesh checks pass", plate)
                else:
                    self.assertFalse((ROOT / "pipeline" / "output" / "geometry" / entry["id"] / "render" / "anchors.json").exists(), entry["id"])
                    self.assertIn("render and placement QA pending", plate)

    def test_every_measured_cad_plate_has_projected_dimensions(self):
        coverage = json.loads((ROOT / "public" / "data" / "plate-coverage.json").read_text())
        by_id = {entry["id"]: entry for entry in self.entries}
        for record in coverage["cadDimensionCalloutPlates"]:
            svg = ET.parse(ROOT / "public" / "plates" / f"{record['id']}.svg").getroot()
            labels = [element.text or "" for element in svg.iter() if element.tag.endswith("text") and element.attrib.get("class") == "dim-callout"]
            self.assertTrue(labels, record["id"])
            if record["kind"] == "measured-model-extents":
                anchors=json.loads((ROOT/'pipeline/output/geometry'/record['id']/'render/anchors.json').read_text())
                positive_axes=sum(d['spanMm']>1e-6 for d in anchors['projectedBoundingDimensions'].values())
                self.assertEqual(len(labels),positive_axes,record['id'])
            elif record["kind"] in {"measured-section-extents", "measured-flat-extents"}:
                self.assertEqual(len(labels), 2, record["id"])
            self.assertTrue(by_id[record["id"]].get("cadModel"), record["id"])

    def test_local_review_metadata_is_merged_into_catalogue_entries(self):
        import tempfile

        previous = build_catalog.REVIEW_STATE_SOURCE
        try:
            with tempfile.TemporaryDirectory() as temp:
                review_path = Path(temp) / "review-state.json"
                review_path.write_text(json.dumps({"bevel": {"status": "approved", "reviewedBy": "local", "reviewedAt": "2026-10-02T00:00:00+00:00", "note": "checked", "fingerprint": "current-plate"}}))
                build_catalog.REVIEW_STATE_SOURCE = review_path
                entries = [{"id": "bevel", "name": "Bevel", "reviewFingerprint": "current-plate"}]
                merge_review_state(entries)
                self.assertEqual(entries[0]["reviewStatus"], "approved")
                self.assertEqual(entries[0]["reviewedBy"], "local")
                self.assertEqual(entries[0]["reviewNote"], "checked")
                entries = [{"id": "bevel", "name": "Bevel", "reviewFingerprint": "changed-plate"}]
                merge_review_state(entries)
                self.assertEqual(entries[0]["reviewStatus"], "needs-review")
                self.assertTrue(entries[0]["reviewOutdated"])
                review_path.write_text(json.dumps({"missing-id": {"status": "approved"}}))
                with self.assertRaisesRegex(ValueError, "invalid review"):
                    merge_review_state([{"id": "bevel"}])
        finally:
            build_catalog.REVIEW_STATE_SOURCE = previous


if __name__ == "__main__":
    unittest.main()
