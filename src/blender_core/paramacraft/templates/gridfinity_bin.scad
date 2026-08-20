// ParamaCraft Gridfinity Modular Storage Bin
// Standard 42mm modular grid storage system with stacking lip and label shelf

/* [Grid Dimensions] */
// Width in Gridfinity units (42mm each)
grid_x = 2; // [1:5]
// Depth in Gridfinity units (42mm each)
grid_y = 1; // [1:5]
// Height in 7mm units (e.g. 3 = 21mm, 6 = 42mm)
grid_z = 4; // [2:10]

/* [Internal Compartments] */
// Subdivide into compartments along X
compartments_x = 2; // [1:4]
// Subdivide into compartments along Y
compartments_y = 1; // [1:4]
// Include front finger scoop curve for small parts
has_scoop = true;
// Include angled top label tab shelf
has_label_shelf = true;

/* [Base & Magnets] */
// Wall thickness (mm)
wall_thickness = 1.2; // [0.8:3.0]
// Magnet corner holes in base (6.5mm for 6x2mm magnets)
magnet_holes = true;

/* [Hidden] */
$fn = 32;
unit_size = 42.0;
total_w = grid_x * unit_size - 0.5;
total_d = grid_y * unit_size - 0.5;
total_h = grid_z * 7.0;

module grid_base_profile() {
    // Standard Gridfinity profile: 42x42 chamfered base
    hull() {
        translate([4, 4, 0]) cylinder(r=3.5, h=2.6);
        translate([38, 4, 0]) cylinder(r=3.5, h=2.6);
        translate([4, 38, 0]) cylinder(r=3.5, h=2.6);
        translate([38, 38, 0]) cylinder(r=3.5, h=2.6);
    }
}

module rounded_box(w, d, h, r) {
    hull() {
        translate([r, r, 0]) cylinder(r=r, h=h);
        translate([w-r, r, 0]) cylinder(r=r, h=h);
        translate([r, d-r, 0]) cylinder(r=r, h=h);
        translate([w-r, d-r, 0]) cylinder(r=r, h=h);
    }
}

difference() {
    union() {
        // Base feet
        for (ix = [0 : grid_x - 1]) {
            for (iy = [0 : grid_y - 1]) {
                translate([ix * unit_size, iy * unit_size, 0])
                    grid_base_profile();
            }
        }
        
        // Main outer body
        translate([0, 0, 2.6])
            rounded_box(total_w, total_d, total_h - 2.6, 3.5);
            
        // Top stacking lip
        translate([0.6, 0.6, total_h])
            rounded_box(total_w - 1.2, total_d - 1.2, 4.4, 2.8);
    }
    
    // Stacking lip top hollow
    translate([1.8, 1.8, total_h])
        rounded_box(total_w - 3.6, total_d - 3.6, 6.0, 2.0);
        
    // Internal compartment cavities
    comp_w = (total_w - (compartments_x + 1) * wall_thickness) / compartments_x;
    comp_d = (total_d - (compartments_y + 1) * wall_thickness) / compartments_y;
    
    for (cx = [0 : compartments_x - 1]) {
        for (cy = [0 : compartments_y - 1]) {
            px = wall_thickness + cx * (comp_w + wall_thickness);
            py = wall_thickness + cy * (comp_d + wall_thickness);
            
            translate([px, py, 4.8]) {
                rounded_box(comp_w, comp_d, total_h + 10, 2.0);
                
                // Finger scoop
                if (has_scoop && cy == 0) {
                    translate([0, 0, 0])
                        rotate([0, 90, 0])
                            cylinder(r=10, h=comp_w);
                }
            }
        }
    }
    
    // Magnet holes in base corners
    if (magnet_holes) {
        for (ix = [0 : grid_x - 1]) {
            for (iy = [0 : grid_y - 1]) {
                base_x = ix * unit_size;
                base_y = iy * unit_size;
                translate([base_x + 7.5, base_y + 7.5, -0.5]) cylinder(r=3.25, h=2.5);
                translate([base_x + 34.5, base_y + 7.5, -0.5]) cylinder(r=3.25, h=2.5);
                translate([base_x + 7.5, base_y + 34.5, -0.5]) cylinder(r=3.25, h=2.5);
                translate([base_x + 34.5, base_y + 34.5, -0.5]) cylinder(r=3.25, h=2.5);
            }
        }
    }
}
