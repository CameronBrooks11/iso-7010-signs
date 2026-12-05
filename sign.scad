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

module artwork(code)
    resize([width, width * 0.875]) // a few sources are drawn slightly too tall
        import(str("black/", code, ".svg"), center=true);

module yellow(code) color("#F9A800") linear_extrude(plate) hull() artwork(code);
module black(code) color("#000000") translate([0, 0, plate]) linear_extrude(raised) artwork(code);

// Two top-level parts, which --enable=lazy-union keeps as two objects in the 3MF
yellow(code);
black(code);
