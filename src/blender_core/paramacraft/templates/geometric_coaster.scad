// ParamaCraft Parametric Drink Coaster & Spill Trap
// Elegant geometric condensation coaster with raised spill lip and drainage grooves

/* [Coaster Dimensions] */
// Outer diameter of coaster (mm)
coaster_diameter = 95.0; // [75:130]
// Total coaster height (mm)
coaster_height = 6.0; // [4.0:12.0]
// Raised outer rim spill barrier width (mm)
rim_width = 3.5; // [2.0:6.0]

/* [Pattern & Drainage] */
// Drainage pattern type
pattern_type = "hexagon_cells"; // [hexagon_cells, concentric_rings, sunburst_rays]
// Drainage groove depth (mm)
groove_depth = 2.0; // [1.0:4.0]
// Number of radial rays or rings
pattern_density = 4; // [2:8]

/* [Base & Stacking] */
// Solid bottom base thickness (mm)
base_thickness = 2.4; // [1.6:5.0]
// Chamfer base bottom for easy pickup
bottom_chamfer = true;

/* [Hidden] */
$fn = 60;
r_outer = coaster_diameter / 2.0;
r_inner = r_outer - rim_width;

module hex_grid_cutouts() {
    cell_r = 7.5;
    dx = cell_r * 1.732 + 1.6;
    dy = cell_r * 1.5 + 1.6;
    
    for (ix = [-4 : 4]) {
        for (iy = [-4 : 4]) {
            off = (iy % 2 != 0) ? dx / 2 : 0;
            px = ix * dx + off;
            py = iy * dy;
            
            if (sqrt(px*px + py*py) < (r_inner - cell_r * 0.8)) {
                translate([px, py, 0])
                    cylinder(r = cell_r, h = groove_depth + 1, $fn=6);
            }
        }
    }
}

module concentric_cutouts() {
    for (i = [1 : pattern_density]) {
        ring_r = (r_inner / (pattern_density + 1)) * i;
        difference() {
            cylinder(r = ring_r + 1.2, h = groove_depth + 1);
            translate([0, 0, -0.5])
                cylinder(r = ring_r - 1.2, h = groove_depth + 2);
        }
    }
}

module sunburst_cutouts() {
    num_rays = pattern_density * 4;
    for (i = [0 : num_rays - 1]) {
        rotate([0, 0, i * 360 / num_rays])
            translate([0, -1.2, 0])
                cube([r_inner - 2, 2.4, groove_depth + 1]);
    }
}

difference() {
    // Outer disc
    cylinder(r = r_outer, h = coaster_height);
    
    // Top recess cavity
    translate([0, 0, base_thickness + groove_depth])
        cylinder(r = r_inner, h = coaster_height);
        
    // Drainage pattern grooves
    translate([0, 0, base_thickness]) {
        if (pattern_type == "hexagon_cells") {
            hex_grid_cutouts();
        } else if (pattern_type == "concentric_rings") {
            concentric_cutouts();
        } else {
            sunburst_cutouts();
        }
    }
    
    // Bottom edge grip chamfer
    if (bottom_chamfer) {
        difference() {
            cylinder(r = r_outer + 2, h = 1.5);
            cylinder(r1 = r_outer - 1.5, r2 = r_outer, h = 1.5);
        }
    }
}
