// ParamaCraft Desk Organizer Template
// Modular grid desk organizer with smooth filleted compartments and stackable rim

/* [Grid Dimensions] */
// Number of compartments along X axis
compartments_x = 2; // [1:5]
// Number of compartments along Y axis
compartments_y = 2; // [1:5]
// Width of each compartment (mm)
comp_width = 40.0; // [20:100]
// Depth of each compartment (mm)
comp_depth = 40.0; // [20:100]
// Total height of the organizer (mm)
height = 35.0; // [15:120]

/* [Wall & Geometry] */
// Outer and divider wall thickness (mm)
wall_thickness = 2.0; // [1.2:5.0]
// Base floor thickness (mm)
floor_thickness = 2.0; // [1.0:6.0]
// External corner rounding radius (mm)
corner_radius = 4.0; // [0.0:12.0]
// Add top stacking lip for nested stacking
stackable_lip = true;

/* [Hidden] */
$fn = 40;

total_w = compartments_x * comp_width + (compartments_x + 1) * wall_thickness;
total_d = compartments_y * comp_depth + (compartments_y + 1) * wall_thickness;

module rounded_cube(size, r) {
    x = size[0];
    y = size[1];
    z = size[2];
    if (r <= 0) {
        cube(size);
    } else {
        hull() {
            translate([r, r, 0]) cylinder(r=r, h=z);
            translate([x - r, r, 0]) cylinder(r=r, h=z);
            translate([r, y - r, 0]) cylinder(r=r, h=z);
            translate([x - r, y - r, 0]) cylinder(r=r, h=z);
        }
    }
}

difference() {
    union() {
        // Main block
        rounded_cube([total_w, total_d, height], corner_radius);
        
        // Stackable top lip if enabled
        if (stackable_lip) {
            translate([wall_thickness / 2, wall_thickness / 2, height])
                rounded_cube([total_w - wall_thickness, total_d - wall_thickness, 2.5], max(1, corner_radius - wall_thickness / 2));
        }
    }
    
    // Hollow out compartments
    for (ix = [0 : compartments_x - 1]) {
        for (iy = [0 : compartments_y - 1]) {
            pos_x = wall_thickness + ix * (comp_width + wall_thickness);
            pos_y = wall_thickness + iy * (comp_depth + wall_thickness);
            
            translate([pos_x, pos_y, floor_thickness])
                rounded_cube([comp_width, comp_depth, height + 10], max(0, corner_radius - wall_thickness));
        }
    }
    
    // Bottom nesting recess if stackable
    if (stackable_lip) {
        translate([wall_thickness / 2 - 0.2, wall_thickness / 2 - 0.2, -0.1])
            rounded_cube([total_w - wall_thickness + 0.4, total_d - wall_thickness + 0.4, 2.7], max(1, corner_radius - wall_thickness / 2));
    }
}
