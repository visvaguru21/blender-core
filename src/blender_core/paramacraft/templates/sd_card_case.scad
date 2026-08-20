/* [Card Capacity] */
// Standard SD Card slots count
sd_slots = 3; // [0:1:8]
// MicroSD (TF) Card slots count
micro_sd_slots = 6; // [0:2:16]

/* [Case Form & Style] */
// Case style
case_style = "pocket_wallet"; // [pocket_wallet:Pocket Card Wallet, organizer_tray:Flat Desktop Tray]
// Case outer thickness in mm
case_thickness = 7.0; // [5.0:0.5:12.0]
// Corner radius in mm
corner_radius = 4.0; // [2.0:1.0:8.0]
// Include keyring / lanyard loop
has_lanyard_loop = true;

/* [Hidden] */
$fn = 32;

// Standard SD card dimensions: 32 x 24 x 2.1 mm
sd_w = 24.6;
sd_l = 32.6;
sd_h = 2.4;

// MicroSD dimensions: 15 x 11 x 1.0 mm
msd_w = 11.4;
msd_l = 15.4;
msd_h = 1.3;

wall = 3.0;
slot_spacing = 3.0;

calc_w = max(sd_w * max(1, sd_slots) + (sd_slots + 1) * slot_spacing, (msd_w + slot_spacing) * max(1, micro_sd_slots/2) + 2*wall);
total_w = max(75.0, calc_w + 10.0);
total_l = 52.0;

module rounded_card_body(w, l, h, r) {
    hull() {
        for (x = [r, w - r]) {
            for (y = [r, l - r]) {
                translate([x, y, 0])
                    cylinder(r = r, h = h);
            }
        }
    }
}

module sd_pocket() {
    cube([sd_w, sd_l, sd_h + 0.5]);
    // Finger push-out notch
    translate([sd_w/2, sd_l/2, -1.0])
        cylinder(r = 6.0, h = sd_h + 3.0, $fn = 24);
}

module msd_pocket() {
    cube([msd_w, msd_l, msd_h + 0.5]);
    // Finger notch
    translate([msd_w/2, msd_l/2, -1.0])
        cylinder(r = 3.5, h = msd_h + 3.0, $fn = 24);
}

difference() {
    // Outer wallet slab
    rounded_card_body(total_w, total_l, case_thickness, corner_radius);
    
    // Standard SD Slots (top row)
    if (sd_slots > 0) {
        step_sd = (total_w - 2 * wall - sd_w * sd_slots) / (sd_slots + 1);
        for (i = [0 : sd_slots - 1]) {
            pos_x = wall + step_sd + i * (sd_w + step_sd);
            translate([pos_x, total_l - sd_l - wall, case_thickness - sd_h])
                sd_pocket();
        }
    }
    
    // MicroSD Slots (bottom row)
    if (micro_sd_slots > 0) {
        step_msd = (total_w - 2 * wall - msd_w * micro_sd_slots) / (micro_sd_slots + 1);
        for (j = [0 : micro_sd_slots - 1]) {
            pos_x = wall + step_msd + j * (msd_w + step_msd);
            translate([pos_x, wall + 2.0, case_thickness - msd_h])
                msd_pocket();
        }
    }
    
    // Lanyard hole
    if (has_lanyard_loop) {
        translate([total_w - 5.0, 5.0, -1.0])
            cylinder(r = 2.2, h = case_thickness + 2.0, $fn = 24);
    }
}
