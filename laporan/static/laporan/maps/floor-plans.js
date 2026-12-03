(function (global) {
  const namespace = "http://www.w3.org/2000/svg";
  const categories = [
    { fill: "#e5eee8", stroke: "#a8c2b1" },
    { fill: "#f2eedd", stroke: "#d4c9a5" },
    { fill: "#e6eaf3", stroke: "#bbc8dc" }
  ];

  function makeRooms(floor, rooms) {
    return rooms.map(function (room, index) {
      return Object.assign({
        id: floor + "." + String(index + 1).padStart(2, "0"),
        type: 0,
        shape: ""
      }, room);
    });
  }

  const groundRooms = makeRooms("0", [
    { name: "Ruang Sekretaris", x: 30, y: 130, w: 70, h: 90, type: 2 },
    { name: "Mushola Pria", x: 385, y: 95, w: 125, h: 115, type: 1 },
    { name: "Kantin GedBar", x: 510, y: 80, w: 170, h: 130, type: 1 },
    { name: "Kantin Ged Barbar", x: 680, y: 75, w: 410, h: 180, type: 1, shape: "M680 75H1090V255H995V320H680Z" },
    { name: "Toilet Barat", x: 140, y: 270, w: 60, h: 48, type: 1 },
    { name: "Lift A", x: 200, y: 270, w: 48, h: 48, type: 2 },
    { name: "Lift B", x: 248, y: 270, w: 48, h: 48, type: 2 },
    { name: "Tangga Darurat Barat", x: 296, y: 270, w: 85, h: 48, type: 2 },
    { name: "Wudu Pria", x: 370, y: 318, w: 48, h: 110, type: 1 },
    { name: "Mushola Wanita", x: 418, y: 318, w: 105, h: 110, type: 1 },
    { name: "Wudu Wanita", x: 523, y: 318, w: 55, h: 110, type: 1 },
    { name: "Tangga Darurat Timur", x: 680, y: 365, w: 85, h: 63, type: 2 },
    { name: "Lift C", x: 765, y: 365, w: 48, h: 63, type: 2 },
    { name: "Lift D", x: 840, y: 320, w: 48, h: 54, type: 2 },
    { name: "Lift E", x: 840, y: 374, w: 48, h: 54, type: 2 },
    { name: "Lift F", x: 1010, y: 255, w: 60, h: 48, type: 2 },
    { name: "Toilet Timur", x: 995, y: 355, w: 95, h: 73, type: 1 },
    { name: "Area Kantin", x: 888, y: 320, w: 107, h: 108, type: 1, shape: "M888 320H995V303H1090V355H995V428H888Z" }
  ]);

  const floorOneRooms = makeRooms("1", [
    { name: "Studio Lt. 1", x: 30, y: 105, w: 120, h: 185, type: 0 },
    { name: "Lab A1.01", x: 150, y: 105, w: 55, h: 95, type: 0 },
    { name: "Lab A1.02", x: 205, y: 105, w: 55, h: 95, type: 0 },
    { name: "Lab A1.03", x: 260, y: 105, w: 55, h: 95, type: 0 },
    { name: "Lab A1.04", x: 315, y: 105, w: 55, h: 95, type: 0 },
    { name: "Ruang BEM", x: 520, y: 65, w: 75, h: 75, type: 2 },
    { name: "", x: 595, y: 65, w: 80, h: 75, type: 2 },
    { name: "Toilet Barat", x: 150, y: 245, w: 48, h: 45, type: 1 },
    { name: "Lift A", x: 198, y: 245, w: 48, h: 45, type: 2 },
    { name: "Lift B", x: 246, y: 245, w: 48, h: 45, type: 2 },
    { name: "Tangga Darurat Barat", x: 294, y: 245, w: 76, h: 45, type: 2 },
    { name: "", x: 400, y: 290, w: 55, h: 105, type: 2 },
    { name: "", x: 455, y: 290, w: 60, h: 105, type: 2 },
    { name: "Kelas", x: 515, y: 290, w: 90, h: 105, type: 0 },
    { name: "Kelas", x: 565, y: 200, w: 45, h: 90, type: 0 },
    { name: "Tangga Darurat Timur", x: 660, y: 335, w: 85, h: 60, type: 2 },
    { name: "Lift C", x: 745, y: 335, w: 45, h: 60, type: 2 },
    { name: "Lift D", x: 820, y: 305, w: 45, h: 45, type: 2 },
    { name: "Lift E", x: 820, y: 350, w: 45, h: 45, type: 2 },
    { name: "Kelas", x: 865, y: 305, w: 80, h: 90, type: 0 },
    { name: "Mushola Lt. 1", x: 945, y: 305, w: 90, h: 90, type: 1 },
    { name: "Toilet Timur", x: 1035, y: 305, w: 90, h: 90, type: 1 },
    { name: "Kelas", x: 900, y: 145, w: 65, h: 85, type: 0 },
    { name: "Kelas", x: 965, y: 145, w: 65, h: 85, type: 0 },
    { name: "Lift F", x: 1050, y: 235, w: 55, h: 45, type: 2 }
  ]);

  function genericRooms(floor) {
    let names;
    if (floor === "4") {
      names = ["Lab. Komputasi", "Lab. Sistem Cerdas", "Lab. Jaringan", "Lab. Rekayasa Perangkat Lunak", "Ruang Diskusi", "Ruang Asisten"];
    } else if (floor === "5") {
      names = ["Ruang Dosen", "Ruang Riset", "Ruang Dosen", "Ruang Riset", "Ruang Diskusi", "Ruang Pertemuan"];
    } else if (floor === "6") {
      names = ["Ruang Administrasi", "Ruang Rapat", "Ruang Pimpinan", "Ruang Pertemuan", "Ruang Tamu", "Ruang Arsip"];
    } else if (floor === "7") {
      names = ["Area Umum", "Area Umum", "Area Umum", "Area Umum", "Area Diskusi", "Area Umum"];
    } else {
      names = ["Ruang Kelas", "Ruang Kelas", "Ruang Kelas", "Ruang Kelas", "Ruang Diskusi", "Ruang Kelas"];
    }

    const positions = [
      [62, 65, 174, 125], [236, 65, 174, 125], [410, 65, 174, 125],
      [62, 254, 174, 148], [236, 254, 174, 148], [410, 254, 174, 148]
    ];
    return makeRooms(floor, names.map(function (name, index) {
      return {
        name: name,
        type: index === 4 ? 1 : Number(floor) > 4 ? 2 : 0,
        x: positions[index][0],
        y: positions[index][1],
        w: positions[index][2],
        h: positions[index][3]
      };
    }));
  }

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
      y: y - (lines.length - 1) * 7,
      "text-anchor": "middle",
      fill: color || "#354d35",
      "font-family": "Arial, sans-serif",
      "font-size": size || 14
    });
    lines.forEach(function (line, index) {
      text.appendChild(node("tspan", { x: x, dy: index ? 15 : 0 }, line));
    });
    parent.appendChild(text);
  }

  function roomLines(name) {
    if (name.indexOf("Tangga Darurat ") === 0) return ["Tangga", "Darurat " + name.slice(15)];
    if (name === "Ruang Sekretaris") return ["Ruang", "Sekretaris"];
    if (name.indexOf("Mushola ") === 0) return ["Mushola", name.slice(8)];
    if (name.indexOf("Kantin ") === 0) return ["Kantin", name.slice(7)];
    if (name.indexOf("Toilet ") === 0) return ["Toilet", name.slice(7)];
    if (name.indexOf("Wudu ") === 0) return ["Wudu", name.slice(5)];
    if (name.indexOf("Lab ") === 0) return ["Lab", name.slice(4)];
    return name.split(" ");
  }

  function addRoom(svg, room) {
    const isNamed = Boolean(room.name.trim());
    const attributes = {
      class: isNamed ? "floor-room" : "floor-plan-unlabeled"
    };
    if (isNamed) {
      Object.assign(attributes, {
        tabindex: "0",
        role: "button",
        "data-room-id": room.id,
        "data-room-name": room.name,
        "aria-label": room.name + ", " + room.id
      });
    } else {
      attributes["aria-hidden"] = "true";
    }
    const group = node("g", attributes);
    group.appendChild(room.shape
      ? node("path", {
        d: room.shape,
        fill: categories[room.type].fill,
        stroke: categories[room.type].stroke,
        "stroke-width": "1.7"
      })
      : node("rect", {
        x: room.x,
        y: room.y,
        width: room.w,
        height: room.h,
        fill: categories[room.type].fill,
        stroke: categories[room.type].stroke,
        "stroke-width": "1.7"
      }));
    if (isNamed) {
      const lines = roomLines(room.name);
      addText(group, room.x + room.w / 2, room.y + room.h / 2 + 5, lines, room.name.length > 24 ? 11 : 14);
      group.appendChild(node("title", {}, room.name + " (" + room.id + ")"));
      function selectRoom() {
        svg.dispatchEvent(new CustomEvent("floorroomselect", {
          detail: { id: room.id, name: room.name }
        }));
      }
      group.addEventListener("click", selectRoom);
      group.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectRoom();
        }
      });
    }
    svg.appendChild(group);
    return group;
  }

  function addMarker(svg, report, width, height, onMarker) {
    const x = report.x / 100 * width;
    const y = report.y / 100 * height;
    const radius = Math.max(9, Math.min(width, height) * 0.018);
    const group = node("g", {
      class: "issue-map-marker",
      tabindex: "0",
      role: "button",
      "aria-label": "Laporan: " + report.judul
    });
    group.appendChild(node("circle", {
      cx: x,
      cy: y,
      r: radius,
      fill: "#b5483a",
      stroke: "#fff",
      "stroke-width": Math.max(2, radius * 0.25)
    }));
    group.appendChild(node("circle", {
      cx: x,
      cy: y,
      r: radius * 0.28,
      fill: "#fff"
    }));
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

  function drawGround(svg, rooms) {
    svg.setAttribute("viewBox", "0 0 1120 490");
    const defs = node("defs");
    const grid = node("pattern", { id: "ground-grid", width: "20", height: "20", patternUnits: "userSpaceOnUse" });
    grid.appendChild(node("path", { d: "M20 0H0V20", fill: "none", stroke: "#e7ebe3", "stroke-width": ".6" }));
    defs.appendChild(grid);
    svg.appendChild(defs);
    svg.appendChild(node("rect", { width: "1120", height: "490", fill: "url(#ground-grid)" }));
    svg.appendChild(node("path", {
      d: "M30 130H340V95H385V210H510V80H680V75H1090V428H578V318H30Z",
      fill: "#fafbf7", stroke: "#81917f", "stroke-width": "2"
    }));
    svg.appendChild(node("path", { d: "M30 222H340V210H680V365H578V318H30Z", fill: "#f0f3ea" }));
    svg.appendChild(node("path", { d: "M155 130H340V210H155ZM30 272H90V318H30Z", fill: "#f4f5f0", stroke: "#b5beaf" }));
    addText(svg, 207, 247, ["LORONG"], 14, "#56664d");
    addText(svg, 600, 280, ["AREA SIRKULASI"], 14, "#56664d");
    addText(svg, 362, 153, ["Security"], 14, "#425e3b");
    rooms.forEach(function (room) { addRoom(svg, room); });
    svg.appendChild(node("path", { d: "M680 212v50m0 28v75", fill: "none", stroke: "#81917f", "stroke-width": "2" }));
  }

  function drawFirst(svg, rooms) {
    svg.setAttribute("viewBox", "0 0 1160 460");
    const defs = node("defs");
    const grid = node("pattern", { id: "first-grid", width: "20", height: "20", patternUnits: "userSpaceOnUse" });
    grid.appendChild(node("path", { d: "M20 0H0V20", fill: "none", stroke: "#e7ebe3", "stroke-width": ".6" }));
    const hatch = node("pattern", { id: "first-hatch", width: "9", height: "9", patternUnits: "userSpaceOnUse", patternTransform: "rotate(40)" });
    hatch.appendChild(node("rect", { width: "9", height: "9", fill: "#edf0e9" }));
    hatch.appendChild(node("path", { d: "M0 0V9", stroke: "#b0baa8", "stroke-width": "2" }));
    defs.append(grid, hatch);
    svg.appendChild(defs);
    svg.appendChild(node("rect", { width: "1160", height: "460", fill: "url(#first-grid)" }));
    svg.appendChild(node("path", {
      d: "M30 105H370V65H675V50H1030V45H1125V395H400V290H30Z",
      fill: "#fafbf7", stroke: "#81917f", "stroke-width": "2"
    }));
    svg.appendChild(node("path", { d: "M150 200H565V290H150ZM610 200H660V395H605V290H610ZM660 230H1125V305H790V335H660Z", fill: "#f0f3ea" }));
    svg.appendChild(node("path", { d: "M675 50H900V105C880 235 705 235 675 140Z", fill: "#f6f7f4" }));
    svg.appendChild(node("path", { d: "M675 140C705 235 880 235 900 105", fill: "none", stroke: "#81917f", "stroke-width": "2" }));
    [
      { x: 370, y: 65, w: 150, h: 135 },
      { x: 900, y: 50, w: 130, h: 95 },
      { x: 1030, y: 45, w: 95, h: 190 }
    ].forEach(function (area) {
      svg.appendChild(node("rect", {
        x: area.x, y: area.y, width: area.w, height: area.h,
        fill: "url(#first-hatch)", stroke: "#a1af97"
      }));
    });
    addText(svg, 350, 227, ["LORONG"], 14, "#56664d");
    addText(svg, 825, 275, ["AREA SIRKULASI"], 14, "#56664d");
    rooms.forEach(function (room) { addRoom(svg, room); });
  }

  function drawGeneric(svg, floor, rooms) {
    svg.setAttribute("viewBox", "0 0 690 470");
    const defs = node("defs");
    const dots = node("pattern", { id: "floor-dots", width: "16", height: "16", patternUnits: "userSpaceOnUse" });
    dots.appendChild(node("circle", { cx: "1", cy: "1", r: ".7", fill: "#dfe4df" }));
    defs.appendChild(dots);
    svg.appendChild(defs);
    svg.appendChild(node("rect", { width: "690", height: "470", fill: "url(#floor-dots)" }));
    svg.appendChild(node("path", { d: "M52 55H594V180H651V280H594V412H52Z", fill: "#fff", stroke: "#88978c", "stroke-width": "3" }));
    svg.appendChild(node("path", { d: "M63 200H584V244H63Z", fill: "#f4f5f1" }));
    addText(svg, 322, 227, ["K O R I D O R"], 11, "#778279");
    rooms.forEach(function (room) {
      const group = addRoom(svg, room);
      [0, 1, 2].forEach(function (index) {
        group.appendChild(node("rect", {
          x: room.x + 22 + index * 49, y: room.y + 13, width: "33", height: "12",
          rx: "2", fill: "none", stroke: categories[room.type].stroke, opacity: ".65"
        }));
      });
    });
    svg.appendChild(node("g", { fill: "#eef0ec", stroke: "#b0bbb0" }));
    const liftCore = svg.lastChild;
    liftCore.appendChild(node("rect", { x: "594", y: "190", width: "47", height: "33" }));
    liftCore.appendChild(node("rect", { x: "594", y: "233", width: "47", height: "36" }));
    liftCore.appendChild(node("path", { d: "M601 239h31m-31 5h31m-31 5h31m-31 5h31m-31 5h31" }));
    addText(svg, 618, 211, ["LIFT"], 10, "#546559");
    svg.appendChild(node("path", { d: "M53 211H35m5-5-6 5 6 5", stroke: "#66816e", fill: "none" }));
    addText(svg, 322, 440, [floor === "7" ? "LANTAI 7 · SKEMA UMUM" : "SISI SELATAN"], 11, "#6b7a6e");
  }

  function render(svg, floor, reports, selectedPin, onMarker) {
    const rooms = floor === "D" ? groundRooms : floor === "1" ? floorOneRooms : genericRooms(floor);
    const width = floor === "D" ? 1120 : floor === "1" ? 1160 : 690;
    const height = floor === "D" ? 490 : floor === "1" ? 460 : 470;
    svg.replaceChildren();

    if (floor === "D") drawGround(svg, rooms);
    else if (floor === "1") drawFirst(svg, rooms);
    else drawGeneric(svg, floor, rooms);

    (reports || []).forEach(function (report) {
      addMarker(svg, report, width, height, onMarker);
    });

    if (selectedPin) {
      const radius = Math.max(10, Math.min(width, height) * 0.021);
      const pin = node("g", { class: "selected-map-pin", "aria-label": "Pin laporan yang dipilih" });
      pin.appendChild(node("circle", {
        cx: selectedPin.x / 100 * width,
        cy: selectedPin.y / 100 * height,
        r: radius,
        fill: "#b5483a",
        stroke: "#fff",
        "stroke-width": "4"
      }));
      pin.appendChild(node("circle", {
        cx: selectedPin.x / 100 * width,
        cy: selectedPin.y / 100 * height,
        r: radius * 0.3,
        fill: "#fff"
      }));
      svg.appendChild(pin);
    }

    return { width: width, height: height, rooms: rooms };
  }

  global.LaporFasilFloorPlans = {
    render: render,
    floorNames: {
      D: "Kantin, ibadah & fasilitas umum",
      "1": "Studio, laboratorium & perkuliahan",
      "2": "Perkuliahan",
      "3": "Perkuliahan & diskusi",
      "4": "Laboratorium",
      "5": "Ruang dosen & riset",
      "6": "Administrasi & pertemuan",
      "7": "Area umum (belum dirinci)"
    }
  };
})(window);
