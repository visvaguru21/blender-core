// Phone Stand — OpenSCAD Template
// A customizable phone/tablet stand with adjustable angle and device width.
// Compatible with MakerWorld Parametric Model Maker.

/* [Device] */
// Device width in mm (e.g., iPhone: 71, iPad Mini: 135)
Device_Width = 75; // [50:250]
// Device thickness in mm
Device_Thickness = 10; // [6:0.5:15]

/* [Stand] */
// Viewing angle in degrees
Viewing_Angle = 65; // [30:5:85]
// Base depth in mm
Base_Depth = 80; // [50:150]
// Stand height in mm
Stand_Height = 15; // [8:40]
// Base thickness in mm
Base_Thickness = 4; // [2:0.5:8]
// Front lip height in mm (holds the device)
Lip_Height = 12; // [5:25]

/* [Style] */
// Add cable routing slot
Cable_Slot = true;
// Cable slot width in mm
Cable_Slot_Width = 15; // [8:30]
// Add grip texture on base
Grip_Texture = false;

/* [Hidden] */
$fn = 40;

module base() {
    // Main base plate
    cube([Device_Width + 20, Base_Depth, Base_Thickness]);
}

module back_support() {
    translate([0, Base_Depth - Base_Thickness, 0])
        rotate([90 - Viewing_Angle, 0, 0])
            cube([Device_Width + 20, Base_Thickness, Stand_Height + 20]);
}

module front_lip() {
    // Device cradle lip
    slot_w = Device_Thickness + 2;
    translate([0, 10, Base_Thickness]) {
        difference() {
            cube([Device_Width + 20, slot_w + Base_Thickness, Lip_Height]);
            // Device slot
            translate([10, Base_Thickness, 2])
                cube([Device_Width, slot_w, Lip_Height]);
        }
    }
}

module cable_slot() {
    if (Cable_Slot) {
        center_x = (Device_Width + 20) / 2;
        translate([center_x - Cable_Slot_Width/2, 10 + Base_Thickness, -1])
            cube([Cable_Slot_Width, Device_Thickness + 2, Base_Thickness + 4]);
    }
}

module grip_dots() {
    if (Grip_Texture) {
        dot_spacing = 6;
        for (x = [5 : dot_spacing : Device_Width + 15])
            for (y = [5 : dot_spacing : Base_Depth - 5])
                translate([x, y, Base_Thickness])
                    cylinder(h = 0.5, r = 1.2);
    }
}

// Assemble
difference() {
    union() {
        base();
        front_lip();
        back_support();
        grip_dots();
    }
    cable_slot();
}
