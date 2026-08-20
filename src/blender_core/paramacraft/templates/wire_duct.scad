/* [Duct Dimensions] */
// Total duct channel length in mm
duct_length = 120.0; // [40.0:10.0:220.0]
// Duct outer width in mm
duct_width = 30.0; // [15.0:5.0:60.0]
// Duct outer height in mm
duct_height = 25.0; // [15.0:5.0:50.0]
// Wall thickness in mm
wall_thickness = 1.8; // [1.2:0.2:3.0]

/* [Finger Slots] */
// Finger slot width for cable breakouts in mm
slot_width = 4.0; // [2.5:0.5:8.0]
// Spacing between finger slots in mm
slot_pitch = 10.0; // [6.0:1.0:18.0]

/* [Mounting & Lid] */
// Part to generate
part = "duct"; // [duct:Slotted Duct Base, lid:Snap-on Lid, both:Both Base and Lid]
// Include bottom countersunk screw holes
has_mount_holes = true;
// Screw hole spacing in mm
mount_hole_pitch = 40.0; // [20.0:5.0:80.0]

/* [Hidden] */
$fn = 28;

module duct_base() {
    difference() {
        // Outer U-channel
        cube([duct_width, duct_length, duct_height]);
        
        // Inner void
        translate([wall_thickness, -1, wall_thickness])
            cube([duct_width - 2 * wall_thickness, duct_length + 2, duct_height]);
            
        // Side finger slots on both walls
        slots_count = floor((duct_length - 10) / slot_pitch);
        for (i = [0 : slots_count - 1]) {
            y_pos = 6.0 + i * slot_pitch;
            // Left wall slot
            translate([-1, y_pos, wall_thickness + 3.0])
                cube([wall_thickness + 2, slot_width, duct_height]);
            // Right wall slot
            translate([duct_width - wall_thickness - 1, y_pos, wall_thickness + 3.0])
                cube([wall_thickness + 2, slot_width, duct_height]);
        }
        
        // Base screw mounting holes
        if (has_mount_holes) {
            holes_count = floor((duct_length - 20) / mount_hole_pitch) + 1;
            for (j = [0 : holes_count - 1]) {
                y_m = 10.0 + j * mount_hole_pitch;
                translate([duct_width / 2, y_m, -1])
                    cylinder(r = 2.2, h = wall_thickness + 2, $fn = 24);
            }
        }
    }
    
    // Top snap-fit retention beads
    translate([0, 0, duct_height - 0.8])
        cube([0.8, duct_length, 0.8]);
    translate([duct_width - 0.8, 0, duct_height - 0.8])
        cube([0.8, duct_length, 0.8]);
}

module duct_lid() {
    lid_w = duct_width + 0.4;
    difference() {
        cube([lid_w, duct_length, 4.0]);
        translate([wall_thickness, -1, 1.6])
            cube([lid_w - 2 * wall_thickness, duct_length + 2, 4.0]);
    }
}

if (part == "duct") {
    duct_base();
} else if (part == "lid") {
    duct_lid();
} else {
    duct_base();
    translate([duct_width + 12.0, 0, 0])
        duct_lid();
}
