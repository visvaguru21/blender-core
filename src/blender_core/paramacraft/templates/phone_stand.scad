// ParamaCraft Smartphone & Tablet Desk Stand
// Ergonomic angled stand with cable cutout and non-slip lip

/* [Stand Dimensions] */
// Width of the stand (mm)
stand_width = 70.0; // [40:140]
// Total height of the back support (mm)
stand_height = 80.0; // [50:160]
// Base depth on the desk (mm)
stand_depth = 75.0; // [50:160]

/* [Phone Cradle] */
// Viewing tilt angle (degrees from horizontal)
tilt_angle = 65.0; // [45:80]
// Shelf depth for phone/case thickness (mm)
slot_depth = 14.0; // [8:25]
// Front retaining lip height (mm)
lip_height = 14.0; // [8:25]

/* [Cable & Structure] */
// Overall wall thickness (mm)
wall_thickness = 4.5; // [3.0:8.0]
// Enable center cable pass-through channel
cable_cutout = true;
// Cable cutout width (mm)
cable_width = 16.0; // [10:30]
// Side lightening cutouts
side_cutouts = true;

/* [Hidden] */
$fn = 36;

module stand_profile() {
    // 2D polygon profile extruded along width
    rad = tilt_angle * 3.14159265 / 180.0;
    cos_a = cos(tilt_angle);
    sin_a = sin(tilt_angle);
    
    // Key vertices
    p0 = [0, 0];
    p1 = [stand_depth, 0];
    p2 = [stand_depth, wall_thickness];
    p3 = [wall_thickness + 10, wall_thickness];
    p4 = [wall_thickness + stand_height * cos_a, wall_thickness + stand_height * sin_a];
    p5 = [stand_height * cos_a, stand_height * sin_a];
    
    // Front lip
    lp0 = [stand_depth - 15, 0];
    lp1 = [stand_depth - 15, slot_depth * sin_a];
    
    polygon(points=[
        [0, 0],
        [stand_depth, 0],
        [stand_depth, wall_thickness + lip_height],
        [stand_depth - wall_thickness, wall_thickness + lip_height],
        [stand_depth - wall_thickness, wall_thickness],
        [stand_depth - slot_depth - wall_thickness, wall_thickness],
        [wall_thickness, wall_thickness + stand_height * sin_a],
        [0, wall_thickness + stand_height * sin_a]
    ]);
}

difference() {
    linear_extrude(height = stand_width) {
        stand_profile();
    }
    
    // Cable pass-through
    if (cable_cutout) {
        translate([-5, 0, (stand_width - cable_width) / 2])
            cube([stand_depth + 10, wall_thickness + 8, cable_width]);
    }
    
    // Side weight-saving triangular cutout
    if (side_cutouts && stand_width > 50) {
        translate([15, 10, -1])
            cylinder(r = 12, h = stand_width + 2);
    }
}
