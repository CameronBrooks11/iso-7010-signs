// Signs in a grid, for the README pictures: just images

use <../sign.scad>

// Sign codes, set by just images
codes = ["W001"];
columns = 10;

for (i = [0:len(codes) - 1])
    translate([(i % columns) * 110, -floor(i / columns) * 110]) {
        base(codes[i]);
        for (k = [1:len(scheme(codes[i])[2])])
            raised_part(codes[i], k);
    }
