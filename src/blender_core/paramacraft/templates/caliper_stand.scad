/* [Caliper Slot] */
// Caliper beam width with clearance in mm
beam_width = 17.5; // [14.0:0.5:24.0]
// Caliper beam thickness in mm
beam_thickness = 4.2; // [3.0:0.2:7.0]
// Depth of caliper slot in mm
slot_depth = 40.0; // [25.0:5.0:60.0]
// Caliper lean back angle in degrees
lean_angle = 12; // [0:2:25]

/* [Base & Features] */
// Base width (X) in mm
base_width = 75.0; // [50.0:5.0:120.0]
// Base length (Y) in mm
base_length = 65.0; // [45.0:5.0:100.0]
// Base block height in mm
base_height = 45.0; // [30.0:5.0:70.0]
// Include small ruler / gauge slot
has_ruler_slot = true;
// Include spare LR44/CR2032 battery slots
has_battery_slots = true;

/* [Hidden] */
$fn = 36;

module rounded_slab(w, l, h, r=6) {
    hull() {
        for (x = [r, w - r]) {
            for (y = [r, l - r]) {
                translate([x, y, 0])
                    cylinder(r = r, h = h);
            }
        }
    }
}

difference() {
    // Sculpted stand body
    rounded_slab(base_width, base_length, base_height, 6);
    
    // Angled top chamfer for ergonomic weight reduction
    translate([-5, -10, base_height])
        rotate([lean_angle + 10, 0, 0])
        translate([0, 0, 0])
            cube([base_width + 10, base_length + 20, 30]);

    // Caliper main vertical slot
    translate([base_width / 2, base_length * 0.45, base_height + 5])
        rotate([-lean_angle, 0, 0])
        translate([-beam_width / 2, -beam_thickness / 2, -slot_depth - 10]) {
            // Main beam slot
            cube([beam_width, beam_thickness, slot_depth + 15]);
            // Thumb wheel clearance pocket
            translate([beam_width/2 - 7, -6, slot_depth - 8])
                cube([14, 12, 20]);
        }
        
    // Spare Ruler slot
    if (has_ruler_slot) {
        translate([12, base_length * 0.8, base_height - 25])
            rotate([-lean_angle, 0, 0])
                cube([30, 2.2, 35]);
    }
    
    // Battery slots for LR44 (11.6mm dia)
    if (has_battery_slots) {
        translate([base_width - 16, base_length * 0.8, base_height - 18])
            cylinder(r = 6.0, h = 10, $fn = 32);
        translate([base_width - 16, base_length * 0.6, base_height - 18])
            cylinder(r = 6.0, h = 10, $fn = 32);
    }
    
    // Bottom weight saving / anti-warp pocket
    translate([8, 8, -1])
        rounded_slab(base_width - 16, base_length - 16, 8, 4);
}
