// ParamaCraft Parametric Cable Clip & Wire Organizer
// Flexible snap-fit desk cable organizer with multiple slots and mounting options

/* [Cable Slots] */
// Cable diameter in mm (e.g. USB-C=4.5, Power=7.0, HDMI=8.5)
cable_diameter = 5.5; // [3.0:14.0]
// Number of cable channels
clip_count = 3; // [1:6]
// Top retention snap gap (mm)
snap_gap = 3.2; // [2.0:8.0]

/* [Body & Mounting] */
// Clip depth / width along extrusion (mm)
clip_depth = 16.0; // [10.0:30.0]
// Outer wall thickness (mm)
wall_thickness = 2.8; // [1.8:5.0]
// Base mounting style
mounting_type = "screw_flange"; // [screw_flange, adhesive_flat]
// Screw mounting hole diameter (mm)
screw_hole_dia = 4.0; // [3.0:6.0]

/* [Hidden] */
$fn = 36;
slot_spacing = cable_diameter + 2 * wall_thickness;
body_width = clip_count * slot_spacing;
body_height = cable_diameter + 2 * wall_thickness;
flange_w = (mounting_type == "screw_flange") ? 14.0 : 0.0;
total_w = body_width + 2 * flange_w;

module clip_2d_profile() {
    difference() {
        // Outer body block
        translate([0, 0])
            square([body_width, body_height]);
            
        // Cable circular channels and top entry slots
        for (i = [0 : clip_count - 1]) {
            cx = wall_thickness + cable_diameter / 2 + i * slot_spacing;
            cy = wall_thickness + cable_diameter / 2;
            
            // Circular channel
            translate([cx, cy])
                circle(r = cable_diameter / 2);
                
            // Top entry funnel
            translate([cx - snap_gap / 2, cy])
                square([snap_gap, body_height]);
                
            // Chamfer entry edges
            translate([cx - snap_gap / 2 - 1, body_height - 2])
                rotate([0, 0, 45])
                    square([2, 2]);
            translate([cx + snap_gap / 2 + 1, body_height - 2])
                rotate([0, 0, 45])
                    square([2, 2]);
        }
    }
}

difference() {
    union() {
        // Center clip channels
        translate([flange_w, 0, 0])
            linear_extrude(height = clip_depth)
                clip_2d_profile();
                
        // Side mounting flanges if enabled
        if (mounting_type == "screw_flange") {
            translate([0, 0, 0])
                cube([total_w, wall_thickness + 1.2, clip_depth]);
        }
    }
    
    // Screw holes in flanges
    if (mounting_type == "screw_flange") {
        translate([flange_w / 2, -1, clip_depth / 2])
            rotate([-90, 0, 0])
                cylinder(r = screw_hole_dia / 2, h = wall_thickness + 10);
                
        translate([total_w - flange_w / 2, -1, clip_depth / 2])
            rotate([-90, 0, 0])
                cylinder(r = screw_hole_dia / 2, h = wall_thickness + 10);
    }
}
