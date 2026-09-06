# 3MF Package Specification & Bambu Studio Internals

Illustrative archive conventions for this repository's writer, not a guarantee
of compatibility with every Bambu Studio version or general 3MF file. Confirm
the installed slicer's actual project structure and accepted metadata. The
reader does not fully handle arbitrary assembly graphs, units, and transforms.

---

## 1. Archive Structure

A 3MF project file is a standard ZIP container with XML, JSON, and geometry files:

```
project.3mf
├── [Content_Types].xml
├── _rels/.rels
├── 3D/
│   └── 3dmodel.model
└── Metadata/
    ├── project_settings.config           # Global slicing settings (JSON)
    ├── model_settings.config             # BBS per-object & per-part configuration (XML)
    ├── Slic3r_PE.config                  # Slic3r/Prusa global config fallback
    ├── Slic3r_PE_model.config            # Slic3r/Prusa volume triangle config fallback
    └── layer_config_ranges.xml           # Layer height range configuration (XML)
```

---

## 2. Geometry & Volume Definition (`3D/3dmodel.model`)

One writer representation concatenates base and modifier geometry. This is not
a universal 3MF requirement; general archives can use multiple objects and
component references. Validate object-local indices and all build transforms.
The following is an incomplete schematic, not an executable archive definition:

```xml
<resources>
  <object id="1" type="model">
    <mesh>
      <vertices>
        <vertex x="-25.000000" y="-25.000000" z="0.000000"/>
        ...
      </vertices>
      <triangles>
        <triangle v1="0" v2="1" v3="2"/>
        ...
      </triangles>
    </mesh>
  </object>
</resources>
```

---

## 3. Volume Subtypes & Metadata (`Metadata/model_settings.config`)

Volume ranges are designated using `<part>` or `<volume>` tags with `subtype="modifier_part"`:

| Subtype | Behavior in Slicer |
|---|---|
| `normal_part` | Standard solid geometry |
| `modifier_part` | Intersecting slicing parameter override volume |
| `support_enforcer` | Forces support generation in intersecting region |
| `support_blocker` | Prevents support generation in intersecting region |
| `negative_part` | Boolean subtracted volume |

```xml
<config>
  <object id="1">
    <metadata key="name" value="bracket"/>
    <part id="1" subtype="normal_part">
      <metadata key="name" value="bracket_body"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="2" subtype="modifier_part">
      <metadata key="name" value="mod_fastener"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <metadata key="wall_loops" value="5"/>
      <metadata key="sparse_infill_density" value="60%"/>
      <metadata key="sparse_infill_pattern" value="cubic"/>
    </part>
  </object>
</config>
```

---

## 4. Layer Height Ranges (`Metadata/layer_config_ranges.xml`)

Layer heights cannot be applied at volume scope; they are specified across Z ranges:

```xml
<objects>
  <object id="1">
    <range min_z="0.000" max_z="15.000">
      <option opt_key="layer_height" value="0.28"/>
    </range>
  </object>
</objects>
```
