/* [Scoop Volume & Bowl] */
// Desired scoop volume capacity in milliliters (ml)
scoop_volume_ml = 15.0; // [2.5:2.5:100.0]
// Bowl shape style
bowl_shape = "hemisphere"; // [hemisphere:Hemispherical Bowl, cylinder:Deep Cylindrical Cup]
// Outer wall thickness in mm
wall_thickness = 2.0; // [1.2:0.2:3.5]
// Include pouring spout notch
has_pour_spout = true;

/* [Handle] */
// Handle length in mm
handle_length = 65.0; // [30.0:5.0:140.0]
// Handle width in mm
handle_width = 12.0; // [8.0:1.0:20.0]
// Handle thickness in mm
handle_thickness = 3.2; // [2.0:0.4:5.0]
// Handle upward tilt angle in degrees
handle_angle = 12; // [0:2:30]
// Include hanging hole at tip
has_hanging_hole = true;

/* [Hidden] */
$fn = 48;

// Calculate radius from volume (V = 2/3 * pi * r^3 in mm^3, where 1 ml = 1000 mm^3)
r_hemi = pow((3 * (scoop_volume_ml * 1000)) / (2 * 3.14159265), 1/3);
r_cyl = pow((scoop_volume_ml * 1000) / (3.14159265 * 1.5), 1/3);
h_cyl = r_cyl * 1.5;

module bowl() {
    if (bowl_shape == "hemisphere") {
        difference() {
            sphere(r = r_hemi + wall_thickness);
            sphere(r = r_hemi);
            // Slice top half
            translate([-r_hemi*2, -r_hemi*2, 0])
                cube([r_hemi*4, r_hemi*4, r_hemi*3]);
        }
    } else {
        difference() {
            cylinder(r = r_cyl + wall_thickness, h = h_cyl + wall_thickness);
            translate([0, 0, wall_thickness])
                cylinder(r = r_cyl, h = h_cyl + 2);
        }
    }
}

module scoop_assembly() {
    // 1. Bowl
    bowl();
    
    // 2. Handle
    effective_r = (bowl_shape == "hemisphere") ? (r_hemi + wall_thickness) : (r_cyl + wall_thickness);
    
    translate([0, effective_r - 1.5, 0])
        rotate([-handle_angle, 0, 0]) {
            difference() {
                hull() {
                    // Attachment joint
                    translate([-handle_width/2, 0, -handle_thickness/2])
                        cube([handle_width, 4, handle_thickness]);
                    // Tip
                    translate([0, handle_length, 0])
                        cylinder(r = handle_width / 2, h = handle_thickness, center = true);
                }
                
                // Hanging hole
                if (has_hanging_hole) {
                    translate([0, handle_length, 0])
                        cylinder(r = 2.5, h = handle_thickness + 2, center = true, $fn = 24);
                }
                
                // Ergonomic thumb depression
                translate([0, handle_length * 0.35, handle_thickness/2 - 0.6])
                    scale([1, 1.8, 0.5])
                        sphere(r = handle_width * 0.35);
            }
        }
}

// Pour spout
difference() {
    scoop_assembly();
    if (has_pour_spout) {
        effective_r = (bowl_shape == "hemisphere") ? (r_hemi + wall_thickness) : (r_cyl + wall_thickness);
        translate([0, -effective_r, 0])
            rotate([30, 0, 0])
                cylinder(r1 = 1, r2 = 6, h = 10, center = true);
    }
}
