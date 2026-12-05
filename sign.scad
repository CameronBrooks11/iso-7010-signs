// ISO 7010 warning sign: a yellow plate with the black artwork raised on top.

/* [Sign] */

// Sign to make
code = "W001"; // [W001:General warning sign, W002:Explosive material, W003:Radioactive material or ionizing radiation, W004:Laser beam, W005:Non-ionizing radiation, W006:Magnetic field, W007:Floor-level obstacle, W008:Drop – fall, W009:Biological hazard, W010:Low temperature/freezing conditions, W011:Slippery surface, W012:Electricity, W013:Guard dog, W014:Forklift trucks and other industrial vehicles, W015:Overhead load, W016:Toxic material, W017:Hot surface, W018:Automatic start-up, W019:Crushing, W020:Overhead obstacle, W021:Flammable material, W022:Sharp element, W023:Corrosive substance, W024:Crushing of hands, W025:Counterrotating rollers, W026:Battery charging, W027:Optical radiation, W028:Oxidizing substance, W029:Pressurized cylinder, W030:Hand crushing between press brake tool, W031:Hand crushing between press brake and material, W032:Rapid movement of workpiece in press brake, W033:Barbed wire, W034:Bull, W035:Falling objects, W036:Fragile roof, W037:Run over by remote operator controlled machine, W038:Sudden loud noise, W039:Falling ice, W040:Roof avalanche, W041:Asphyxiating atmosphere, W042:Arc flash, W043:Thin ice, W044:Slipway, W045:Towed water activity area, W046:Surf craft area, W047:Deep water, W048:Shallow water – diving, W049:Submerged objects, W050:Sudden drop in swimming or leisure pools, W051:Unprotected edge, W052:Unstable cliff edge, W053:Unstable cliff, W054:Shark, W055:Sewage effluent outfall, W056:Tsunami hazard zone, W057:Strong currents, W058:Boating area, W059:Sand yachting, W060:Incoming tides, W061:Quicksand or mud/deep mud or silt, W062:Kite surfing, W063:Parasailing, W064:Strong winds, W065:High surf or large breaking waves, W066:Deep shelving beach, W067:Crocodiles and alligators or caymans, W068:Falling into water when stepping on or off a floating surface, W069:Jellyfish, W070:Step down, W071:Substance or mixture presenting a health hazard, W072:Substance or mixture that can cause an environmental hazard, W073:Large-scale fire zone, W074:Tornado zone, W075:Active volcano zone, W076:Debris flow zone, W077:Flood zone, W078:Landslide zone, W079:Hot content, W080:Hot steam, W082:Crevasses under snow, W083:Avalanche, W084:Thunderstorm, W085:Typhoon/hurricane/cyclone zone, W087:High sound volume levels, W088:Moving blades, W089:Moving gears]
/* [Size] */

// Width of the sign (mm)
width = 100; // [20:5:300]
// Thickness of the yellow plate (mm)
plate = 2; // [0.4:0.2:6]
// Height of the black artwork above the plate (mm)
raised = 0.6; // [0.2:0.2:3]

/* [Hidden] */

$fn = 24;

module artwork(code)
    resize([width, width * 0.875]) // a few sources are drawn slightly too tall
        import(str("black/", code, ".svg"), center=true);

module yellow(code) color("#F9A800") linear_extrude(plate) hull() artwork(code);
module black(code) color("#000000") translate([0, 0, plate]) linear_extrude(raised) artwork(code);

// Two top-level parts, which --enable=lazy-union keeps as two objects in the 3MF
yellow(code);
black(code);
