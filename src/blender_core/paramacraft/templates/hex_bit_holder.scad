/* [Grid Layout] */
// Number of bit rows (Y)
rows = 3; // [1:1:8]
// Number of bit columns (X)
cols = 6; // [2:1:16]
// Spacing between bit centers in mm
bit_spacing = 11.5; // [9.5:0.5:16.0]
// Tilt angle of bits towards user in degrees
tilt_angle = 15; // [0:5:45]

/* [Bit & Magnet Sizing] */
// Standard 1/4" hex bit flat-to-flat diameter with tolerance in mm
hex_size = 7.1; // [6.8:0.1:7.8]
// Depth of hex bit insertion pocket in mm
socket_depth = 12.0; // [8.0:1.0:22.0]
// Base magnet hole diameter in mm (0 for none)
magnet_dia = 6.2; // [0:0.1:10.0]
// Magnet pocket depth in mm
magnet_depth = 2.4; // [0:0.2:4.0]

/* [Tray Body] */
// Base block thickness in mm
base_height = 20.0; // [14.0:1.0:35.0]
// Corner chamfer radius in mm
chamfer_r = 3.0; // [1.0:0.5:6.0]

/* [Hidden] */
$fn = 32;
total_w = (cols - 1) * bit_spacing + 2 * 8.0;
total_l = (rows - 1) * bit_spacing + 2 * 8.0;

module hex_socket(h_size, depth) {
    cylinder(r = (h_size / 2) / cos(30), h = depth + 2, $fn = 6);
}

module rounded_block(w, l, h, r) {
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
    // Solid tray body
    rounded_block(total_w, total_l, base_height, chamfer_r);
    
    // Angled hex sockets
    for (r = [0 : rows - 1]) {
        for (c = [0 : cols - 1]) {
            pos_x = 8.0 + c * bit_spacing;
            pos_y = 8.0 + r * bit_spacing;
            
            translate([pos_x, pos_y, base_height])
                rotate([-tilt_angle, 0, 0])
                translate([0, 0, -socket_depth]) {
                    hex_socket(hex_size, socket_depth);
                    // Entrance chamfer for easy bit insertion
                    translate([0, 0, socket_depth - 1.5])
                        cylinder(r1 = (hex_size/2)/cos(30), r2 = (hex_size/2)/cos(30) + 1.2, h = 2.5, $fn = 6);
                }
        }
    }
    
    // Bottom magnet holes
    if (magnet_dia > 0 && magnet_depth > 0) {
        for (mx = [12.0, total_w - 12.0]) {
            for (my = [12.0, total_l - 12.0]) {
                translate([mx, my, -0.5])
                    cylinder(r = magnet_dia / 2, h = magnet_depth + 0.5, $fn = 36);
            }
        }
    }
}
