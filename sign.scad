// ISO 7010 warning sign: a yellow plate with the black artwork raised on top.

// Sign code, matching a file in black/
code = "W001";
// Width of the sign (mm)
width = 100;
// Thickness of the yellow plate (mm)
plate = 2;
// Height of the black artwork above the plate (mm)
raised = 0.6;

$fn = 24;

module artwork()
    resize([width, width * 0.875])  // a few sources are drawn slightly too tall
        import(str("black/", code, ".svg"), center = true);

color("#F9A800") linear_extrude(plate) hull() artwork();
color("#000000") translate([0, 0, plate]) linear_extrude(raised) artwork();
