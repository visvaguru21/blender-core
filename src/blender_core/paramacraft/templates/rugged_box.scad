/* [Dimensions] */
// Interior length in mm
inner_length = 80; // [40:5:180]
// Interior width in mm
inner_width = 50; // [30:5:140]
// Interior box base depth in mm
base_depth = 25; // [15:5:80]
// Lid depth in mm
lid_depth = 12; // [8:2:40]
// Outer wall thickness in mm
wall_thickness = 2.4; // [1.6:0.4:4.0]
// Corner radius in mm
corner_radius = 5.0; // [2:1:12]

/* [Lid & Seal] */
// Include silicone gasket seal channel
has_gasket_channel = true;
// Latch clasp tabs count
latch_count = 2; // [1:1:3]
// Hinge pin hole diameter in mm
hinge_pin_dia = 2.4; // [1.6:0.2:3.5]

/* [Interior Grid] */
// Number of divider compartments (X)
dividers_x = 1; // [1:1:4]
// Number of divider compartments (Y)
dividers_y = 1; // [1:1:3]

/* [Part Selection] */
// Which part to render
part_to_render = "both"; // [both:Base and Lid, base:Base Box Only, lid:Lid Only]

/* [Hidden] */
$fn = 40;
tol = 0.3;
outer_l = inner_length + 2 * wall_thickness;
outer_w = inner_width + 2 * wall_thickness;

module rounded_box(l, w, h, r) {
    hull() {
        for (x = [r, l - r]) {
            for (y = [r, w - r]) {
                translate([x, y, 0])
                    cylinder(r = r, h = h);
            }
        }
    }
}

module box_base() {
    difference() {
        // Outer shell
        rounded_box(outer_l, outer_w, base_depth, corner_radius);
        
        // Inner cavity
        translate([wall_thickness, wall_thickness, wall_thickness])
            rounded_box(inner_length, inner_width, base_depth + 1, max(1, corner_radius - wall_thickness));
            
        // Gasket groove on top rim
        if (has_gasket_channel) {
            translate([wall_thickness / 2, wall_thickness / 2, base_depth - 1.2])
                difference() {
                    rounded_box(outer_l - wall_thickness, outer_w - wall_thickness, 2, corner_radius - wall_thickness/2);
                    translate([1.2, 1.2, -0.5])
                        rounded_box(outer_l - wall_thickness - 2.4, outer_w - wall_thickness - 2.4, 3, max(1, corner_radius - wall_thickness/2 - 1.2));
                }
        }
    }
    
    // Internal dividers
    if (dividers_x > 1) {
        step_x = inner_length / dividers_x;
        for (i = [1 : dividers_x - 1]) {
            translate([wall_thickness + i * step_x - wall_thickness/2, wall_thickness, wall_thickness])
                cube([wall_thickness, inner_width, base_depth - wall_thickness - 2]);
        }
    }
    if (dividers_y > 1) {
        step_y = inner_width / dividers_y;
        for (j = [1 : dividers_y - 1]) {
            translate([wall_thickness, wall_thickness + j * step_y - wall_thickness/2, wall_thickness])
                cube([inner_length, wall_thickness, base_depth - wall_thickness - 2]);
        }
    }
    
    // Hinge lugs on back
    translate([outer_l * 0.25, -3, base_depth - 6])
        hinge_lug();
    translate([outer_l * 0.75, -3, base_depth - 6])
        hinge_lug();
        
    // Latch catch tabs on front
    if (latch_count == 1) {
        translate([outer_l / 2 - 6, outer_w, base_depth - 8])
            latch_catch();
    } else {
        step = outer_l / (latch_count + 1);
        for (k = [1 : latch_count]) {
            translate([k * step - 6, outer_w, base_depth - 8])
                latch_catch();
        }
    }
}

module hinge_lug() {
    difference() {
        cube([10, 5, 8]);
        translate([5, -1, 4])
            rotate([-90, 0, 0])
                cylinder(r = hinge_pin_dia / 2, h = 7, $fn = 24);
    }
}

module latch_catch() {
    difference() {
        cube([12, 4, 6]);
        translate([2, 1.5, 1.5])
            cube([8, 3, 3]);
    }
}

module box_lid() {
    difference() {
        rounded_box(outer_l, outer_w, lid_depth, corner_radius);
        translate([wall_thickness, wall_thickness, wall_thickness])
            rounded_box(inner_length, inner_width, lid_depth + 1, max(1, corner_radius - wall_thickness));
    }
    
    // Mating lip
    translate([wall_thickness + tol, wall_thickness + tol, lid_depth])
        difference() {
            rounded_box(inner_length - 2*tol, inner_width - 2*tol, 2.5, max(1, corner_radius - wall_thickness - tol));
            translate([1.2, 1.2, -0.5])
                rounded_box(inner_length - 2*tol - 2.4, inner_width - 2*tol - 2.4, 4, max(1, corner_radius - wall_thickness - tol - 1.2));
        }
}

// Render logic
if (part_to_render == "base") {
    box_base();
} else if (part_to_render == "lid") {
    box_lid();
} else {
    // Both arranged on build plate
    box_base();
    translate([0, outer_w + 12, 0])
        box_lid();
}
