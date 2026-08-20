// ParamaCraft Customizable Key Tag & Nameplate
// Personalized 3D text with rounded base plate, raised border, and keyring hole

/* [Text & Typography] */
// Name or word to display on the tag
tag_text = "MAKER";
// Font size (height of letters in mm)
font_size = 14.0; // [8:28]
// Height of the extruded letters above base (mm)
text_height = 2.4; // [1.0:5.0]

/* [Base Plate] */
// Base plate thickness (mm)
base_thickness = 2.4; // [1.2:5.0]
// Margin padding around text (mm)
border_padding = 6.0; // [3.0:15.0]
// Corner rounding radius (mm)
corner_radius = 4.0; // [0.0:10.0]
// Add raised outer accent border
has_border = true;

/* [Keyring Attachment] */
// Keyring hole diameter (mm)
hole_diameter = 4.5; // [3.0:8.0]
// Keyring attachment position
hole_position = "left"; // [left, right, top, none]

/* [Hidden] */
$fn = 36;
approx_text_len = len(tag_text) * (font_size * 0.7) + 2;
plate_w = approx_text_len + 2 * border_padding + (hole_position == "left" || hole_position == "right" ? 10 : 0);
plate_h = font_size + 2 * border_padding + (hole_position == "top" ? 10 : 0);

module rounded_plate(w, h, t, r) {
    if (r <= 0) {
        cube([w, h, t]);
    } else {
        hull() {
            translate([r, r, 0]) cylinder(r=r, h=t);
            translate([w-r, r, 0]) cylinder(r=r, h=t);
            translate([r, h-r, 0]) cylinder(r=r, h=t);
            translate([w-r, h-r, 0]) cylinder(r=r, h=t);
        }
    }
}

difference() {
    union() {
        // Base plate
        rounded_plate(plate_w, plate_h, base_thickness, corner_radius);
        
        // Raised border
        if (has_border) {
            difference() {
                rounded_plate(plate_w, plate_h, base_thickness + 1.2, corner_radius);
                translate([1.6, 1.6, base_thickness])
                    rounded_plate(plate_w - 3.2, plate_h - 3.2, 5, max(1, corner_radius - 1.6));
            }
        }
        
        // 3D Text
        text_x = (hole_position == "left") ? border_padding + 10 : border_padding;
        text_y = border_padding;
        
        translate([text_x, text_y, base_thickness])
            linear_extrude(height = text_height)
                text(tag_text, size = font_size, font = "Liberation Sans:style=Bold", valign = "bottom");
    }
    
    // Keyring hole cutout
    if (hole_position == "left") {
        translate([border_padding + hole_diameter / 2, plate_h / 2, -1])
            cylinder(r = hole_diameter / 2, h = base_thickness + 10);
    } else if (hole_position == "right") {
        translate([plate_w - border_padding - hole_diameter / 2, plate_h / 2, -1])
            cylinder(r = hole_diameter / 2, h = base_thickness + 10);
    } else if (hole_position == "top") {
        translate([plate_w / 2, plate_h - border_padding - hole_diameter / 2, -1])
            cylinder(r = hole_diameter / 2, h = base_thickness + 10);
    }
}
