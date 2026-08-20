// ParamaCraft Parametric Battery Storage Caddy
// Compact organizer for AA, AAA, 18650, CR2032 with finger extraction slots

/* [Battery Specification] */
// Standard battery format
battery_type = "AA"; // [AA, AAA, 18650, CR2032]
// Number of battery rows (X)
rows = 4; // [1:8]
// Number of battery columns (Y)
cols = 3; // [1:6]

/* [Geometry & Enclosure] */
// Holder wall thickness (mm)
wall_thickness = 1.8; // [1.2:3.5]
// Base floor thickness (mm)
floor_thickness = 2.0; // [1.2:4.0]
// Corner rounding radius (mm)
corner_radius = 3.0; // [0.0:8.0]
// Add front finger access notch for easy battery extraction
finger_notches = true;

/* [Hidden] */
$fn = 32;

// Lookup battery diameter and height
bat_d = (battery_type == "AAA") ? 10.8 :
        (battery_type == "AA")   ? 14.8 :
        (battery_type == "18650") ? 18.8 :
        (battery_type == "CR2032") ? 20.5 : 14.8;

holder_h = (battery_type == "AAA") ? 25.0 :
           (battery_type == "AA")   ? 30.0 :
           (battery_type == "18650") ? 38.0 :
           (battery_type == "CR2032") ? 12.0 : 30.0;

cell_w = bat_d + 1.2;
pitch_x = cell_w + wall_thickness;
pitch_y = cell_w + wall_thickness;

total_w = rows * pitch_x + wall_thickness;
total_d = cols * pitch_y + wall_thickness;

module rounded_caddy_box(w, d, h, r) {
    if (r <= 0) {
        cube([w, d, h]);
    } else {
        hull() {
            translate([r, r, 0]) cylinder(r=r, h=h);
            translate([w-r, r, 0]) cylinder(r=r, h=h);
            translate([r, d-r, 0]) cylinder(r=r, h=h);
            translate([w-r, d-r, 0]) cylinder(r=r, h=h);
        }
    }
}

difference() {
    // Outer solid enclosure
    rounded_caddy_box(total_w, total_d, holder_h + floor_thickness, corner_radius);
    
    // Cylindrical battery cavities
    for (rx = [0 : rows - 1]) {
        for (cy = [0 : cols - 1]) {
            pos_x = wall_thickness + cell_w / 2 + rx * pitch_x;
            pos_y = wall_thickness + cell_w / 2 + cy * pitch_y;
            
            translate([pos_x, pos_y, floor_thickness])
                cylinder(r = cell_w / 2, h = holder_h + 10);
                
            // Side finger push notch
            if (finger_notches && (rx == 0 || rx == rows - 1 || cy == 0 || cy == cols - 1)) {
                translate([pos_x, pos_y, floor_thickness + 10])
                    cube([cell_w * 0.8, cell_w * 0.8, holder_h + 10], center=true);
            }
        }
    }
}
