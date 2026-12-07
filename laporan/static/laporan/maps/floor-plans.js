(function (global) {
  const namespace = "http://www.w3.org/2000/svg";
  const colors = [
    { fill: "var(--map-cell-0-fill, #e5eee8)", stroke: "var(--map-cell-0-stroke, #a8c2b1)" },
    { fill: "var(--map-cell-1-fill, #f2eedd)", stroke: "var(--map-cell-1-stroke, #d4c9a5)" },
    { fill: "var(--map-cell-2-fill, #e6eaf3)", stroke: "var(--map-cell-2-stroke, #bbc8dc)" },
    { fill: "var(--map-cell-3-fill, #e8ede4)", stroke: "var(--map-cell-3-stroke, #84937e)" }
  ];

  function cell(x, y, right, bottom, name, type, label) {
    return {
      box: [x, y, right, bottom],
      name: name,
      type: type === undefined ? 3 : type,
      label: label
    };
  }

  function hatch(x, y, right, bottom) {
    return Object.assign(cell(x, y, right, bottom), { hatch: true });
  }

  function lift(x, y, letter) {
    return cell(x, y, x + 30, y + 30, "Lift " + letter, 2, "L");
  }

  function stair(x, y, right, bottom, isEast) {
    return Object.assign(
      cell(x, y, right, bottom, "Tangga Darurat " + (isEast ? "Timur" : "Barat"), 2, "Tangga|Darurat"),
      { outside: Boolean(isEast) }
    );
  }

  function west(x, y, lowerEdge) {
    const bottom = lowerEdge === undefined ? y + 60 : lowerEdge;
    const toilet = cell(x, y + 30, x + 90, y + 60, "Toilet Barat", 1, "Toilet");
    if (bottom > y + 60) {
      toilet.shape = "M" + x + " " + (y + 30) + "H" + (x + 90) + "V" + (y + 60) +
        "H" + (x + 180) + "V" + bottom + "H" + x + "Z";
    }
    return [
      toilet,
      cell(x, y, x + 30, y + 30),
      lift(x + 30, y, "A"),
      lift(x + 60, y, "B"),
      stair(x + 90, y, x + 180, y + 60, false)
    ];
  }

  function east(x, y, dx, tx, right, top, hatchX, hatchY) {
    return [
      hatch(hatchX, top, right, hatchY),
      lift(right - 30, hatchY - 30, "F"),
      stair(x, y - 60, x + 90, y, true),
      lift(x + 60, y - 30, "C"),
      cell(dx, y - 30, dx + 30, y),
      lift(dx, y - 90, "D"),
      lift(dx, y - 60, "E"),
      cell(tx, y - 60, right, y, "Toilet Timur", 1, "Toilet")
    ];
  }

  function row(edges, y, bottom, names) {
    return names.map(function (name, index) {
      return cell(edges[index], y, edges[index + 1], bottom, name || undefined);
    });
  }

  function outline(x, top, right, bottom, step, low) {
    return "M" + x + " " + top + "H" + right + "V" + bottom + "H" + step + "V" + low + "H" + x + "Z";
  }

  const layouts = {
    D: {
      view: [35, 28, 1460, 410],
      wall: outline(56, 47, 1473, 339, 491, 281),
      corridors: [[144, 181], [375, 198]],
      divider: "M985 47V260",
      cells: [
        cell(56,47,232,161,"Ruang Sekretaris",2,"Ruang|Sekretaris"),
        cell(289,47,491,164,"Ruang Staf SDM",2,"Ruang Staf|SDM"),
        cell(491,47,551,164,"Security",2),
        cell(551,47,695,164,"Mushola Pria",1,"Mushola|Pria"),
        Object.assign(cell(695,47,985,200,"Kantin GedBar",1,"Kantin|GedBar"), { shape:"M695 47H985V339H724V250H695Z" }),
        Object.assign(cell(985,47,1385,200,"Kantin Ged Barbar",1,"Kantin|GedBarBar"), { shape:"M985 47H1385V191H1473V279H1385V339H985Z" }),
        Object.assign(cell(1156,252,1385,339,"Area Kantin",1), { shape:"M1156 252H1385V339H1156Z" }),
        cell(56,192,115,281,"Ruang Arsip",2,"Ruang|Arsip"),
        Object.assign(cell(115,192,173,281,"Ruang Staf Keuangan",2,"Ruang Staf|Keuangan"), { outside:true }),
        cell(173,192,232,281,"Ruang UKS",1,"Ruang|UKS"),
        ...west(314,221),
        cell(289,221,314,281),
        Object.assign(cell(491,250,551,339,"Tempat Wudu Pria",1,"Tempat Wudu|Pria"), { outside:true }),
        cell(551,250,665,339,"Mushola Wanita",1,"Mushola|Wanita"),
        Object.assign(cell(665,250,724,339,"Tempat Wudu Wanita",1,"Tempat Wudu|Wanita"), { outside:true }),
        ...east(985,339,1126,1385,1473,103,1385,192),
        cell(1385,47,1473,103)
      ]
    },
    "1": {
      view: [35, 495, 1460, 385],
      wall: outline(55,514,1478,806,492,744),
      corridors: [[381,663]],
      cells: [
        Object.assign(cell(55,514,202,744,"Stulo Lt. 1",0,"Stulo"), { shape:"M55 514H202V685H287V744H55Z" }),
        ...["A1.01","A1.02","A1.03","A1.04"].map(function (code, index) {
          return cell([202,274,347,419][index],514,[274,347,419,493][index],627,"Lab " + code,0,code);
        }),
        ...row([519,633],514,571,["A1.05"]),
        ...row([519,633],571,629,["A1.06"]),
        hatch(633,514,808,598),
        cell(808,514,895,570,"Ruang BEM",2,"Ruang|BEM"),
        cell(895,514,983,570,"RISTEK",2),
        Object.assign(hatch(994,514,1194,625), { shape:"M994 514H1194Q1184 624 1085 625Q1010 624 994 514Z" }),
        ...row([1213,1302,1387],514,655,["A1.51","A1.52"]),
        ...west(313,684),
        cell(287,684,313,744),
        cell(493,686,637,806,"Humas dan Kemahasiswaan",2,"Humas dan|Kemahasiswaan"),
        hatch(637,718,839,806),
        ...row([865,982],632,717,["A1.09"]),
        ...row([839,982],717,806,["A1.10"]),
        ...east(982,806,1126,1387,1478,514,1387,655),
        ...row([1156,1270],716,806,["A1.54"]),
        cell(1270,716,1387,806,"Mushola Lt. 1",1,"Mushola")
      ]
    },
    "2": {
      view: [35,875,1460,385],
      wall: outline(55,895,1478,1187,492,1127),
      corridors: [[626,1066]],
      cells: [
        cell(202,895,492,1038,"Auditorium Dr. Indro Suwandi",1,"Auditorium|Dr. Indro Suwandi"),
        ...row([492,595,693],895,1009,["A2.05","A2.06"]),
        hatch(693,895,809,1009),
        ...row([809,897],895,963,["A2.07"]),
        ...row([897,982],895,1009,["A2.08"]),
        hatch(982,895,1068,1067),
        cell(1068,895,1213,1038,"Ruang Rapat A2.50",2,"Ruang Rapat|A2.50"),
        ...row([1213,1299,1387],895,1038,["A2.51","A2.52"]),
        ...west(313,1067),
        cell(287,1067,313,1127),
        ...row([492,650,810],1097,1187,["A2.10","A2.09"]),
        ...east(982,1187,1126,1387,1478,895,1387,1038),
        ...row([1156,1270,1387],1097,1187,["A2.54","A2.53"])
      ]
    },
    "3": {
      view: [140,39,1400,365],
      wall: "M365 149H517V59H1520V329H365Z",
      corridors: [[465,187]],
      cells: [
        ...row([517,635,754,896,1015],59,148,["A3.01","A3.02","A3.03","A3.04"]),
        hatch(1015,59,1103,207),
        cell(1103,59,1252,177,"Ruang Rapat A3.50",2,"Ruang Rapat|A3.50"),
        ...row([1252,1339,1427],59,177,["A3.51","A3.52"]),
        cell(365,265,605,329,"Toilet Barat",1,"Toilet"),
        hatch(365,205,455,265),
        lift(395,205,"A"),
        lift(425,205,"B"),
        stair(455,205,548,265,false),
        ...row([605,800,1015],239,329,["A3.06","A3.05"]),
        ...east(1015,329,1162,1427,1520,59,1427,177),
        ...row([1192,1308,1427],237,329,["A3.54","A3.53"])
      ]
    },
    "5": {
      view: [140,400,1400,390],
      wall: outline(161,419,1517,716,512,686),
      corridors: [[410,582]],
      cells: [
        ...row([161,277],419,565,["A5.03"]),
        cell(161,565,277,686),
        cell(337,463,455,543),
        cell(605,419,746,469),
        cell(605,469,746,535),
        cell(789,419,900,473),
        cell(789,473,900,535),
        cell(900,419,1010,535),
        ...west(337,595,686),
        ...row([604,723,853,1010],599,716,["","",""]),
        hatch(1010,419,1099,565),
        cell(1099,419,1246,565,"Ruang Rapat A5.50",2,"Ruang Rapat|A5.50"),
        ...row([1246,1334,1423],419,565,["A5.51","A5.52"]),
        ...east(1010,716,1158,1423,1517,419,1423,565),
        cell(1188,625,1423,716,"Stulo Lt. 5",0,"Stulo")
      ]
    },
    "6": {
      view: [140,787,1400,390],
      wall: outline(162,806,1517,1104,512,1073),
      corridors: [[819,967]],
      cells: [
        ...row([162,278],806,982,["A6.01"]),
        hatch(162,982,278,1073),
        ...row([278,397],806,890,["A6.02"]),
        hatch(485,806,515,920),
        ...row([606,729,859,1011],806,922,["A6.07","A6.08","A6.09"]),
        ...west(337,982,1073),
        ...row([605,725,855,1011],986,1104,["A6.12","A6.11","A6.10"]),
        hatch(1011,806,1101,981),
        cell(1101,806,1248,952,"Ruang Rapat A6.50",2,"Ruang Rapat|A6.50"),
        ...row([1248,1423],806,952,["A6.01"]),
        ...east(1011,1104,1158,1423,1517,806,1423,952),
        hatch(1188,1011,1253,1104),
        ...row([1253,1423],1011,1104,["A6.02"])
      ]
    },
    "7": {
      view: [100,26,1440,365],
      wall: outline(120,46,1516,352,483,320),
      corridors: [[389,213]],
      cells: [
        cell(120,46,240,320,"Study Room KKI",1,"Study|Room|KKI"),
        ...row([240,365,483],46,166,["",""]),
        ...row([579,715,845,996],46,165,["A7.11","A7.12","A7.13"]),
        ...west(303,227,320),
        ...row([577,699,834,996],231,352,["A7.16","A7.15","A7.14"]),
        cell(996,46,1516,352,"Auditorium",1)
      ]
    }
  };

  function node(tag, attrs, text) {
    const element = document.createElementNS(namespace, tag);
    Object.keys(attrs || {}).forEach(function (key) {
      element.setAttribute(key, attrs[key]);
    });
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function addText(parent, x, y, lines, size, color) {
    const text = node("text", {
      x: x,
      y: y - (lines.length - 1) * 9,
      "text-anchor": "middle",
      fill: color || "var(--map-text, #263d30)",
      "font-family": "Arial, sans-serif",
      "font-size": size || 18,
      "pointer-events": "none"
    });
    lines.forEach(function (line, index) {
      text.appendChild(node("tspan", { x: x, dy: index ? 19 : 0 }, line));
    });
    parent.appendChild(text);
  }

  function addCell(svg, floor, item, index, rooms) {
    const box = item.box;
    const x = box[0], y = box[1], right = box[2], bottom = box[3];
    const geometry = item.shape
      ? node("path", { d: item.shape })
      : node("rect", { x: x, y: y, width: right - x, height: bottom - y });
    const id = floor + "." + String(index + 1).padStart(2, "0");
    const paint = {
      fill: item.hatch ? "url(#floor-hatch)" : colors[item.type].fill,
      stroke: colors[item.type].stroke,
      "stroke-width": "2"
    };
    Object.keys(paint).forEach(function (key) { geometry.setAttribute(key, paint[key]); });

    if (!item.name) {
      svg.appendChild(geometry);
      return;
    }

    const group = node("g", {
      class: "floor-room",
      tabindex: "0",
      role: "button",
      "data-room-id": id,
      "data-room-name": item.name,
      "aria-label": item.name + ", " + id
    });
    group.appendChild(geometry);
    const lines = (item.label || item.name).split("|");
    const centerX = (x + right) / 2;
    const centerY = item.outside ? bottom + 20 : (y + bottom) / 2 - (lines.length - 1) * 9 + 6;
    addText(group, centerX, centerY, lines, lines[0] === "L" ? 16 : 18);
    group.appendChild(node("title", {}, item.name + " (" + id + ")"));

    function selectRoom() {
      svg.dispatchEvent(new CustomEvent("floorroomselect", {
        detail: { id: id, name: item.name }
      }));
    }
    group.addEventListener("click", selectRoom);
    group.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectRoom();
      }
    });
    svg.appendChild(group);
    rooms.push({
      id: id,
      name: item.name,
      type: item.type,
      x: x,
      y: y,
      w: right - x,
      h: bottom - y
    });
  }

  function addMarker(svg, report, view, onMarker) {
    const x = view[0] + report.x / 100 * view[2];
    const y = view[1] + report.y / 100 * view[3];
    const radius = Math.max(12, Math.min(view[2], view[3]) * 0.015);
    const group = node("g", {
      class: "issue-map-marker",
      tabindex: "0",
      role: "button",
      "aria-label": "Laporan: " + report.judul
    });
    group.appendChild(node("circle", {
      cx: x, cy: y, r: radius, fill: "#b5483a", stroke: "#fff",
      "stroke-width": "4"
    }));
    group.appendChild(node("circle", { cx: x, cy: y, r: radius * 0.3, fill: "#fff" }));
    group.appendChild(node("title", {}, report.judul + " — " + report.status));
    group.addEventListener("click", function (event) {
      event.stopPropagation();
      onMarker(report);
    });
    group.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        onMarker(report);
      }
    });
    svg.appendChild(group);
  }

  function drawFloor(svg, floor, layout) {
    const view = layout.view;
    svg.setAttribute("viewBox", view.join(" "));
    const defs = node("defs");
    const grid = node("pattern", {
      id: "floor-grid", width: "30", height: "30", patternUnits: "userSpaceOnUse"
    });
    grid.appendChild(node("path", {
      d: "M30 0H0V30", fill: "none", stroke: "var(--map-grid, #dce4da)", "stroke-width": "1"
    }));
    const hatchPattern = node("pattern", {
      id: "floor-hatch", width: "10", height: "10", patternUnits: "userSpaceOnUse",
      patternTransform: "rotate(40)"
    });
    hatchPattern.appendChild(node("rect", { width: "10", height: "10", fill: "var(--map-hatch-bg, #e8ede4)" }));
    hatchPattern.appendChild(node("path", { d: "M0 0V10", stroke: "var(--map-hatch-stroke, #84937e)", "stroke-width": "3" }));
    defs.append(grid, hatchPattern);
    svg.appendChild(defs);
    svg.appendChild(node("rect", {
      x: view[0], y: view[1], width: view[2], height: view[3], fill: "url(#floor-grid)"
    }));
    svg.appendChild(node("path", {
      d: layout.wall, fill: "var(--map-wall, #fafbf7)", stroke: "var(--map-wall-stroke, #697c69)", "stroke-width": "2.5"
    }));
    layout.cells.forEach(function (item, index) {
      addCell(svg, floor, item, index, layout.rooms);
    });
    if (layout.divider) {
      svg.appendChild(node("path", {
        d: layout.divider, stroke: "var(--map-wall-stroke, #697c69)", "stroke-width": "2",
        "stroke-dasharray": "9 8", "pointer-events": "none"
      }));
    }
    layout.corridors.forEach(function (position, index) {
      addText(svg, position[0], position[1], ["KORIDOR"], 18, "var(--map-corridor, #536747)");
    });
  }

  function render(svg, floor, reports, selectedPin, onMarker) {
    const layout = layouts[floor];
    if (!layout) throw new RangeError("Denah lantai tidak tersedia: " + floor);
    layout.rooms = [];
    svg.replaceChildren();
    drawFloor(svg, floor, layout);

    (reports || []).forEach(function (report) {
      addMarker(svg, report, layout.view, onMarker);
    });

    if (selectedPin) {
      const x = layout.view[0] + selectedPin.x / 100 * layout.view[2];
      const y = layout.view[1] + selectedPin.y / 100 * layout.view[3];
      const radius = Math.max(14, Math.min(layout.view[2], layout.view[3]) * 0.018);
      const pin = node("g", { class: "selected-map-pin", "aria-label": "Pin laporan yang dipilih" });
      pin.appendChild(node("circle", {
        cx: x, cy: y, r: radius, fill: "#b5483a", stroke: "#fff", "stroke-width": "4"
      }));
      pin.appendChild(node("circle", { cx: x, cy: y, r: radius * 0.3, fill: "#fff" }));
      svg.appendChild(pin);
    }

    return {
      width: layout.view[2],
      height: layout.view[3],
      view: layout.view,
      rooms: layout.rooms
    };
  }

  global.LaporFasilFloorPlans = {
    render: render,
    floorNames: {
      D: "Administrasi, kantin & fasilitas umum",
      "1": "Stulo, ruang kegiatan & layanan",
      "2": "Auditorium & ruang perkuliahan",
      "3": "Ruang perkuliahan & rapat",
      "5": "Stulo & ruang perkuliahan",
      "6": "Ruang perkuliahan & rapat",
      "7": "Study room & auditorium"
    }
  };
})(window);
