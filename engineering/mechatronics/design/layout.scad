// SmartDrive 3A packaging model. Millimetres, ground at z = 0.
// Regenerate from design.toml and layout.toml using render_layout.py.
$fn = 48;
wheel_radius = 80;
wheel_track = 420;
wheel_width = 35;
wheel_x = 10;
support_x = -245;
support_radius = 33;
body_length = 600;
body_width = 400;
body_height = 160;
body_center_height = 175;
deck_length = 420;
deck_width = 320;
deck_x = 25;
deck_center_height = 265;
left_motor = [-45, 80, 128, 60, 152, 60];
right_motor = [-45, -80, 128, 60, 152, 60];
battery = [-175, 0, 170.5, 150, 68, 135];
controller = [215, 0, 144, 90, 80, 26];
left_bridge = [115, 124, 132, 56, 46, 24];
right_bridge = [115, -124, 132, 56, 46, 24];
logic_bay = [-165, 115, 161, 126, 80, 100];
power_bay = [-165, -115, 161, 126, 80, 100];

module envelope(p, hue) {
    color(hue) translate([p[0], p[1], p[2]]) cube([p[3], p[4], p[5]], center = true);
}
module motor(p) {
    color("darkorange") translate([p[0], p[1], p[2]]) rotate([90, 0, 0])
        cylinder(d = p[3], h = p[4], center = true);
}
module wheel(side) {
    color("dimgray") translate([wheel_x, side * wheel_track / 2, wheel_radius])
        rotate([90, 0, 0]) cylinder(h = wheel_width, r = wheel_radius, center = true);
}
module drive_axis(side, p) {
    color("silver") hull() {
        for (point = [[wheel_x, wheel_radius], [p[0], p[2]]])
            translate([point[0], side * (wheel_track / 2 - wheel_width / 2 - 15.5), point[1]])
                rotate([90, 0, 0])
                cylinder(r = 12, h = 10, center = true);
    }
}

envelope([0, 0, body_center_height, body_length, body_width, body_height], [0.68, 0.74, 0.83, 0.18]);
envelope([deck_x, 0, deck_center_height, deck_length, deck_width, 12], [0.32, 0.42, 0.53, 0.35]);
wheel(1);
wheel(-1);
color("silver") translate([support_x, 0, support_radius]) sphere(r = support_radius);
motor(left_motor);
motor(right_motor);
drive_axis(1, left_motor);
drive_axis(-1, right_motor);
envelope(battery, "teal");
envelope(controller, "royalblue");
envelope(left_bridge, "indianred");
envelope(right_bridge, "indianred");
envelope(logic_bay, "cornflowerblue");
envelope(power_bay, "rosybrown");
