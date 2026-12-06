"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useSyncExternalStore,
  type ReactNode,
} from "react";

export type Lang = "th" | "en";

const th: Record<string, string> = {
  "brand.name": "BKK CCTV",
  "brand.sub": "ศูนย์สังเกตการจราจร",
  "nav.overview": "ภาพรวม",
  "nav.map": "แผนที่กล้อง",
  "nav.insights": "ข้อค้นพบ",
  "nav.about": "ที่มาข้อมูล",
  "nav.compare": "เทียบกล้อง",
  "nav.skip": "ข้ามไปเนื้อหาหลัก",
  "nav.collapse": "ย่อแถบด้านข้าง",
  "nav.expand": "ขยายแถบด้านข้าง",
  "cmd.title": "ค้นหาด่วน",
  "cmd.placeholder": "ค้นหาหน้า หรือกล้อง…",
  "cmd.pages": "หน้า",
  "cmd.cameras": "กล้อง",
  "cmd.empty": "ไม่พบผลลัพธ์",
  "cmd.hint": "↑↓ เลือก · Enter เปิด · Esc ปิด",
  "cmd.open": "ค้นหาด่วน",
  "tour.start": "นำเสนอ",
  "tour.next": "ถัดไป",
  "tour.prev": "ย้อนกลับ",
  "tour.done": "จบ",
  "tour.skip": "ข้าม",
  "tour.step": "ขั้นที่ {n}/{m}",
  "compare.title": "เทียบสองกล้อง",
  "compare.lede": "เลือกคู่กล้องเพื่อเทียบจังหวะรายชั่วโมง ค่าเฉลี่ย และชั่วโมงพีค",
  "compare.cameraA": "กล้อง A",
  "compare.cameraB": "กล้อง B",
  "compare.hint": "เลือกจากรายการ หรือแชร์ลิงก์ที่มี ?a= และ ?b= ใน URL",
  "compare.hourly": "จำนวนรถต่อภาพรายชั่วโมง",
  "compare.summary": "สรุปรายกล้อง",
  "theme.toLight": "สลับเป็นโหมดสว่าง",
  "theme.toDark": "สลับเป็นโหมดมืด",
  "lang.switch": "เปลี่ยนภาษา",

  "common.camera": "กล้อง",
  "common.cameras": "กล้อง",
  "common.vehiclesPerImage": "คัน/ภาพ",
  "common.vehicles": "คัน",
  "common.hour": "ชั่วโมง",
  "common.hours": "ชั่วโมง",
  "common.cameraHours": "ชม.",
  "common.images": "ภาพ",
  "common.counted": "ภาพที่นับได้",
  "common.average": "เฉลี่ย",
  "common.total": "รวม",
  "common.share": "สัดส่วน",
  "common.peak": "สูงสุด",
  "common.low": "ต่ำสุด",
  "common.mean": "ค่าเฉลี่ย",
  "common.median": "ค่ากลาง",
  "common.day": "วัน",
  "common.week": "สัปดาห์",
  "common.all": "ทั้งหมด",
  "common.noData": "ไม่มีข้อมูล",
  "common.source": "ที่มา",
  "common.method": "วิธี",
  "common.more": "เพิ่มเติม",
  "common.back": "ย้อนกลับ",
  "common.view": "ดู",
  "common.openCamera": "เปิดรายละเอียดกล้อง",
  "common.cluster": "กลุ่ม",
  "common.lanes": "เลน",
  "common.close": "ปิด",

  "chart.car": "รถยนต์",
  "chart.motorcycle": "จักรยานยนต์",
  "chart.bus": "รถบัส",
  "chart.truck": "รถบรรทุก",
  "chart.total": "รวม",
  "chart.vehicles": "คัน/ภาพ",
  "chart.mean": "เฉลี่ย",

  "overview.title": "ถนนกรุงเทพฯ ใน 60,204 เฟรม",
  "overview.lede":
    "ภาพนิ่งจากกล้องวงจรปิด 99 จุดทั่วกรุงเทพฯ ระหว่าง 25–31 ส.ค. 2026 เวลา 06:00–21:00 น. ทุกเฟรมถูกนับรถด้วยโมเดล YOLO26s ที่ปรับจูนแล้ว",
  "overview.meta": "25–31 ส.ค. 2026 · 06:00–21:00 ICT",
  "overview.scope": "99 กล้อง · 7 วัน",
  "overview.model": "YOLO26s fine-tuned",
  "overview.filmstrip": "ความหนาแน่นรายวัน–ชั่วโมง",
  "overview.filmstripNote":
    "ช่องละ 1 ชั่วโมง–กล้อง เฉลี่ยจากทุกกล้อง · ไม่แสดง 21:00 น. เพราะมีเพียง 1 เฟรมต่อกล้อง",
  "overview.hourlyHint": "จุดคือชั่วโมงที่รถมากที่สุด · ค่าเฉลี่ยคันต่อภาพ",
  "overview.qualityLine":
    "ข้อมูลครอบคลุม {n}% ({ok} ชั่วโมง–กล้อง) · ข้อค้นพบทั้งหมดอยู่ใน",
  "overview.legendLow": "เห็นรถน้อย",
  "overview.legendHigh": "เห็นรถมาก",
  "overview.peakLabel": "ชั่วโมงคึกคักที่สุด",
  "overview.peakNote": "ของสัปดาห์ เฉลี่ยทุกกล้อง",
  "overview.quietLabel": "ชั่วโมงที่เงียบที่สุด",
  "overview.quietNote": "ของสัปดาห์ เฉลี่ยทุกกล้อง",
  "overview.busiestLabel": "กล้องที่เห็นรถมากที่สุด",
  "overview.busiestNote": "คันต่อภาพ เฉลี่ยทั้งสัปดาห์",
  "overview.statCameras": "กล้องที่มีข้อมูล",
  "overview.statFrames": "ภาพที่นับได้",
  "overview.statHours": "ชั่วโมง–กล้อง",
  "overview.statAverage": "รถเฉลี่ยต่อภาพ",
  "overview.statFramesNote": "จาก 60,704 เฟรม (99.2%)",
  "overview.statHoursNote": "ครอบคลุม 112 ชั่วโมงต่อกล้อง",
  "overview.hoursPerCamera": "เฉลี่ย {n} ชั่วโมงต่อกล้อง",
  "overview.coverageNote": "ครอบคลุม {n}%",
  "overview.weekday": "วันธรรมดา",
  "overview.weekend": "สุดสัปดาห์",
  "overview.weekdayAvg": "เฉลี่ยวันธรรมดา",
  "overview.weekendAvg": "เฉลี่ยสุดสัปดาห์",
  "filter.title": "ตัวกรอง",
  "filter.days": "วัน",
  "filter.all": "ทุกวัน",
  "filter.hours": "ช่วงเวลา",
  "filter.to": "ถึง",
  "filter.reset": "ล้างตัวกรอง",
  "filter.note": "ตัวเลขและกราฟด้านล่างคำนวณใหม่ตามตัวกรอง ยกเว้นตารางกล้องอันดับต้นที่ใช้ค่าทั้งสัปดาห์",
  "filter.empty": "ไม่มีข้อมูลในช่วงที่เลือก",
  "kpi.avg": "รถเฉลี่ยต่อภาพ",
  "kpi.peak": "ชั่วโมงที่รถมากที่สุด",
  "kpi.images": "ภาพที่นับได้",
  "kpi.cameraHours": "กล้อง-ชั่วโมง",
  "kpi.vsWeek": "ทั้งสัปดาห์ {n}",
  "overview.hourlyTitle": "จังหวะการจราจรในหนึ่งวัน",
  "overview.hourlyDesc": "จำนวนรถเฉลี่ยต่อภาพในแต่ละชั่วโมง",
  "overview.mixTitle": "ส่วนผสมของรถ",
  "overview.mixDesc": "สัดส่วนตามวันและช่วงเวลาที่เลือก",
  "overview.dailyTitle": "ภาพรวมรายวัน",
  "overview.dailyDesc": "วันเสาร์–อาทิตย์เห็นรถน้อยลงชัดเจน",
  "overview.topTitle": "กล้องที่เห็นรถมากที่สุด",
  "overview.topDesc": "ค่าเฉลี่ยตลอดสัปดาห์",
  "overview.clustersTitle": "รูปแบบรายวันของ 99 กล้อง",
  "overview.clustersDesc": "แบ่งด้วย K-means จากรูปทรงโปรไฟล์หลังปรับสเกลตามกล้อง",
  "overview.qualityTitle": "คุณภาพข้อมูล",
  "overview.qualityDesc":
    "ภาพ 60,204 จาก 60,704 เฟรมผ่านการนับ คิดเป็น 99.2% ส่วนที่เหลือเป็นภาพที่พื้นที่นับไม่ตรงกับ ROI หรือภาพเสีย กล้อง 1815 ถูกตัดออกทั้งกล้อง",
  "overview.coverageOk": "ชั่วโมง–กล้องที่ผ่านเกณฑ์",
  "overview.coverageNoImages": "ไม่มีภาพในชั่วโมงนั้น",
  "overview.coverageFlagged": "ภาพถูก flag ทั้งหมด",
  "overview.limitation":
    "ข้อจำกัด: ภาพนิ่งวัดจำนวนรถที่เห็นในกรอบ ณ เวลาถ่าย ไม่ใช่ปริมาณรถที่ไหลผ่านต่อชั่วโมง และผลนับยังเป็นค่าทำนายของโมเดล (MAE 2.51 คัน/ภาพ)",

  "map.title": "แผนที่ 99 กล้อง",
  "map.lede": "เลือกกลุ่มรูปแบบหรือค้นหาชื่อจุด แล้วเปิดรายละเอียดของแต่ละกล้อง",
  "map.search": "ค้นหาชื่อกล้องหรือรหัส",
  "map.filter": "กลุ่มรูปแบบ",
  "map.all": "ทั้งหมด",
  "map.volume": "ขนาดวงกลม = รถเฉลี่ยต่อภาพ",
  "map.selected": "กล้องที่เลือก",
  "map.noResult": "ไม่พบกล้องที่ตรงกับคำค้น",
  "map.showing": "แสดง {n} กล้อง",
  "map.tiles": "แผนที่ Esri · World Gray Canvas",
  "map.open": "เปิดรายละเอียด",

  "camera.direction": "ทิศทาง",
  "camera.coords": "พิกัด",
  "camera.weekTitle": "หนึ่งสัปดาห์ของกล้องนี้",
  "camera.weekDesc": "ค่าเฉลี่ยรถต่อภาพรายชั่วโมง เทียบกับ PM2.5 ของพื้นที่",
  "camera.partialHour": "ไม่แสดง 21:00 น. เพราะมีเพียง 1 เฟรมต่อกล้อง",
  "camera.hourTitle": "โปรไฟล์รายชั่วโมง",
  "camera.hourDesc": "เฉลี่ยทุกวัน แยกตามประเภทรถ",
  "camera.rainTitle": "ฝนเทียบกับช่วงแห้ง",
  "camera.rainDesc": "จับคู่ชั่วโมงของวันและประเภทวัน",
  "camera.poiTitle": "สภาพแวดล้อมรอบกล้อง",
  "camera.poiDesc": "นับสถานที่ภายในรัศมี 300 เมตร",
  "camera.rail": "สถานีรถไฟ",
  "camera.bus": "ป้ายรถเมล์",
  "camera.school": "โรงเรียน",
  "camera.hospital": "โรงพยาบาล",
  "camera.lanes": "จำนวนเลน",
  "camera.peak": "ชั่วโมงที่เห็นรถมากที่สุด",
  "camera.noRain": "ไม่มีข้อมูลฝนพอเทียบ",
  "camera.rainSignificant": "ผ่านการทดสอบแบบคิดรวมทุกกล้อง (p {p})",
  "camera.rainNotSignificant": "ยังไม่ผ่านการทดสอบ (p {p})",
  "camera.rainWet": "ช่วงฝน",
  "camera.rainDry": "ช่วงแห้ง",
  "camera.rainDiff": "ต่างกัน {v} คัน/ภาพ",
  "camera.usableShare": "สัดส่วนภาพที่ใช้ได้",
  "camera.notFound": "ไม่พบกล้องนี้",
  "camera.notFoundDesc": "กล้องหมายเลขนี้ไม่มีอยู่ในชุดข้อมูล 99 กล้อง",
  "camera.weekdayAvg": "เฉลี่ยตามชั่วโมงของวัน",
  "camera.hoursNote": "จาก 105 ชั่วโมง",
  "camera.weekTotal": "รวมทั้งสัปดาห์",

  "ext.pmUnit": "PM2.5 (µg/m³)",
  "ext.axisLeft": "แกนซ้าย",
  "ext.axisRight": "แกนขวา",
  "ext.caveat":
    "PM2.5 เป็นค่ากริดจากโมเดล Open-Meteo ไม่ใช่เซ็นเซอร์ริมถนน ความสัมพันธ์เป็นเชิงพรรณนา เทียบภายในกล้องเดียวกัน",
  "ext.traffyCaveat":
    "Traffy Fondue นับเรื่องร้องเรียนในรัศมี 500 ม. ทั้งสัปดาห์ หมวดจราจรจัดจากคำในข้อความ จึงเป็นค่าประมาณ",
  "ext.panelTitle": "PM2.5 และเรื่องร้องเรียน",
  "ext.panelDesc": "ข้อมูลภายนอกที่ join กับกล้องนี้ด้วยรหัสกล้องและชั่วโมง",
  "ext.traffyLabel": "Traffy 500 ม.",
  "ext.traffyValue": "เรื่อง (จราจร {n})",
  "ext.rhoLabel": "ρ รถ กับ PM2.5",
  "ext.rhoNote": "Spearman จาก {n} ชั่วโมงที่มีทั้งสองค่า",
  "ext.rhoNone": "ข้อมูลไม่พอ (ต้องมีอย่างน้อย {n} ชั่วโมง)",
  "ext.traffyMedian": "ค่ากลางทุกกล้อง {all} เรื่อง (จราจร {traffic})",
  "ext.sectionTag": "ข้อมูลเสริม",
  "ext.sectionTitle": "จราจรกับ PM2.5 และเรื่องร้องเรียน",
  "ext.sectionDesc":
    "รวมข้อมูลภายนอก 2 แหล่งเข้ากับผลนับรถรายกล้อง×ชั่วโมง: PM2.5 จาก Open-Meteo Air Quality และเรื่องร้องเรียนจาก Traffy Fondue ในรัศมี 500 ม.",
  "ext.findingFlat":
    "ค่ากลางของ ρ ระหว่างรถกับ PM2.5 ภายในกล้องคือ {median} และเป็นบวกใน {pos} จาก {n} กล้อง จึงยังไม่พบความสัมพันธ์ที่สม่ำเสมอในสัปดาห์นี้",
  "ext.findingTrend":
    "ค่ากลางของ ρ ระหว่างรถกับ PM2.5 ภายในกล้องคือ {median} และเป็นบวกใน {pos} จาก {n} กล้อง",
  "ext.cityTitle": "โปรไฟล์รายชั่วโมงระดับเมือง",
  "ext.cityDesc": "ค่าเฉลี่ยทุกกล้องในแต่ละชั่วโมงของวัน ตลอดสัปดาห์",
  "ext.rhoTitle": "การกระจายของ ρ รายกล้อง",
  "ext.rhoDesc": "Spearman ρ ระหว่างรถต่อภาพกับ PM2.5 รายชั่วโมงในกล้องเดียวกัน",
  "ext.rhoAxis": "เฉพาะกล้องที่มีอย่างน้อย {n} ชั่วโมง",
  "ext.traffyTitle": "เรื่องร้องเรียนด้านจราจรรอบกล้อง",
  "ext.traffyDesc": "5 กล้องที่มีเรื่องหมวดจราจรในรัศมี 500 ม. มากที่สุด",
  "ext.statRho": "ค่ากลาง ρ",
  "ext.statPositive": "กล้องที่ ρ > 0",
  "ext.statTraffy": "Traffy ต่อกล้อง (ค่ากลาง)",
  "ext.pmRange": "PM2.5 ทั้งสัปดาห์อยู่ระหว่าง {lo}–{hi} µg/m³",
  "ext.reports": "เรื่อง",
  "ext.traffic": "จราจร",
  "insights.title": "สี่ข้อค้นพบจากข้อมูลหนึ่งสัปดาห์",
  "insights.lede":
    "อ่านจาก 60,047 ภาพที่ผ่านการตรวจคุณภาพ ครอบคลุม 99 กล้อง และ 10,100 จาก 11,200 ชั่วโมง–กล้อง เกณฑ์ขั้นต่ำคือ 3 ภาพที่นับได้ต่อชั่วโมง",
  "insights.note":
    "ทุกข้อเป็นสถิติเชิงพรรณนาจากสัปดาห์เดียว ไม่ใช่การคาดการณ์ และผลนับมีความคลาดเคลื่อนจากโมเดล",
  "tidal.kicker": "ข้อค้นพบที่ 1",
  "tidal.title": "ทิศทางสลับตามเวลา ชัดที่สุดหน้าบิ๊กซีลาดพร้าว",
  "tidal.desc":
    "แต่ละกล้องเห็นถนนไม่เท่ากัน จึงหารจำนวนรถด้วยค่าเฉลี่ยของกล้องตัวเองก่อน กราฟจึงเทียบสองทิศของคู่เดียวกันได้ตรง ๆ ค่าบวกหมายถึงทิศ A มีรถมากกว่าทิศ B",
  "tidal.chartTitle": "ปริมาณรถสองทิศทางรายชั่วโมง",
  "tidal.pair": "คู่กล้อง",
  "tidal.swing": "ระยะแกว่ง",
  "tidal.p": "p-value",
  "tidal.days": "วันที่เครื่องหมายตรงกัน",
  "tidal.index": "ดัชนี",  "tidal.high": "สูงสุด",
  "tidal.low": "ต่ำสุด",
  "tidal.zero": "สมดุล",
  "tidal.select": "เลือกคู่กล้อง",

  "rain.kicker": "ข้อค้นพบที่ 2",
  "rain.title": "ฝนกับจำนวนรถ ค่ากลางเกือบเป็นศูนย์",
  "rain.desc":
    "ค่ากลางของผลต่างฝน–แห้งใน 99 กล้องอยู่ใกล้ศูนย์ มีเพียงแยกเสาชิงช้าที่ผ่านการทดสอบแบบคิดรวมทุกกล้อง (p < 0.05)",
  "rain.chartTitle": "ผลต่างฝน − แห้ง 10 อันดับแรก",
  "rain.median": "ค่ากลางทั้งชุด",
  "rain.significant": "ผ่านการทดสอบแบบคิดรวมทุกกล้อง (p < 0.05)",
  "rain.tested": "ทดสอบสลับข้อมูลฝน 240 วิธี",
  "rain.effect": "คัน/ภาพ",
  "rain.wet": "ฝน",
  "rain.dry": "แห้ง",
  "rain.note":
    "ค่าลบหมายถึงเห็นรถน้อยลงในช่วงฝน แท่งที่จางคือผลที่ยังไม่ผ่านการทดสอบแบบคิดรวมทุกกล้อง",

  "lag.kicker": "ข้อค้นพบที่ 3",
  "lag.title": "เวลาหน่วงบนรัชดาฯ ต่างกันตามคู่กล้อง",
  "lag.desc":
    "ค่าสหสัมพันธ์เพียร์สัน วัดจากจำนวนรถเฉลี่ยช่วงละ 15 นาที ของ 5 คู่กล้องที่สัมพันธ์แรงที่สุด ทั้ง 5 คู่มีค่าสูงสุดที่เวลาหน่วง 0 หรือติดลบ จึงยังไม่ยืนยันว่ากระแสจราจรไหลตามทิศทางเดินรถ",
  "lag.chartTitle": "ความสัมพันธ์สูงสุดรายคู่กล้อง",
  "lag.max": "สหสัมพันธ์สูงสุด",
  "lag.zero": "ที่เวลาหน่วง 0",
  "lag.at": "เวลาหน่วง {n} นาที",
  "lag.bins": "ช่วงเวลา",
  "lag.boundary": "ค่าสูงสุดชนขอบการค้นหา",
  "lag.table": "รายละเอียด 5 คู่",
  "lag.upstream": "ต้นทาง",
  "lag.downstream": "ปลายทาง",

  "cluster.kicker": "ข้อค้นพบที่ 4",
  "cluster.title": "รูปแบบรายวันแบ่งได้สามกลุ่ม",
  "cluster.desc":
    "ค่าซิลูเอตสูงสุด 0.28 ที่ 2 กลุ่ม และ 0.20 ที่ 3 กลุ่ม รูปแบบจึงต่อเนื่องมากกว่าแยกขาด แต่การแบ่ง 3 กลุ่มยังแยกพีคเย็นแรงออกจากพีคเย็นอ่อนได้ชัด",
  "cluster.chartTitle": "โปรไฟล์รายชั่วโมง",
  "cluster.profileUnit": "เท่าของค่าเฉลี่ยกล้อง",
  "cluster.members": "กล้อง",
  "cluster.rail": "สถานีรถไฟเฉลี่ย",
  "cluster.railUnit": "แห่ง/กล้อง",
  "cluster.mean": "รถเฉลี่ย",
  "cluster.explore": "ดูกล้องในกลุ่มนี้บนแผนที่",
  "cluster.poiNote":
    "ตัวเลขสถานีเป็นสถิติเชิงพรรณนา นับสถานีเดียวกันซ้ำได้เมื่ออยู่ในรัศมีของหลายกล้อง",

  "tidal.b1":
    "คู่ 136/137 หน้าบิ๊กซีลาดพร้าวแกว่งมากที่สุด 0.62 (p = 0.001) ช่วง 06:00 น. ทิศ 137 อยู่ที่ 62% ของค่าเฉลี่ยกล้อง ส่วน 20:00 น. ทิศ 136 อยู่ที่ 84%",
  "tidal.b2": "5 จาก 6 คู่มีระยะแกว่งเกินกว่าที่สุ่มได้ (p < 0.05)",
  "tidal.b3":
    "ดัชนีก่อนปรับสเกลอ่านผิดได้ เพราะกล้องแต่ละตัวเห็นรถไม่เท่ากัน จึงหารด้วยค่าเฉลี่ยของกล้องตัวเองก่อน",
  "tidal.note":
    "ทดสอบด้วยการสลับป้ายชั่วโมงภายในคู่ 1,000 รอบ ใช้เฉพาะชั่วโมงที่จับคู่ได้อย่างน้อย 4 วัน",

  "rain.b1": "ค่ากลางผลต่างฝน − แห้ง = −0.04 คันต่อภาพ (−0.7%)",
  "rain.b2": "56% ของกล้องเห็นรถน้อยลงตอนฝน ใกล้ครึ่ง",
  "rain.b3":
    "แยกเสาชิงช้าเป็นจุดเดียวที่ผ่าน family-wise p = 0.029 เห็น 7.00 คันต่อภาพในฝน เทียบกับ 11.67 ในช่วงแห้ง",
  "rain.b4":
    "ทดสอบโดยสลับข้อมูลฝนทั้งวันพร้อมกันทุกกล้องภายในประเภทวันเดียวกันครบ 240 วิธี",
  "rain.notSignificant": "ไม่ผ่านเกณฑ์แบบคิดรวมทุกกล้อง",
  "rain.hoverHint": "ชี้ที่แท่งเพื่อดูชื่อกล้อง",

  "lag.b1": "ทั้ง 5 คู่มีค่าสหสัมพันธ์สูงสุดที่เวลาหน่วงศูนย์หรือค่าลบ",
  "lag.b2":
    "127 → 225 สูงสุด r = 0.340 ที่ −15 นาที ใกล้กับ r = 0.331 ที่ศูนย์ จาก 348 ช่วงเวลา",
  "lag.b3": "หลักฐานยังไม่พอระบุเวลาที่รถติดลามตามทิศทางการเดินรถ",
  "lag.note":
    "Pearson r จากค่าเฉลี่ยจำนวนรถช่วงละ 15 นาที ใช้ช่วงอ้างอิงชุดเดียวกันทุกค่าหน่วงในคู่เดียวกัน",

  "cluster.b1": "พีคเช้า 25 กล้อง สูงสุด 07:00 น. ที่ 1.41 เท่าของค่าเฉลี่ย",
  "cluster.b2": "เย็นชัด 21 กล้อง สูงสุด 17:00 น. ที่ 1.57 เท่า",
  "cluster.b3": "เย็นอ่อน 53 กล้อง สูงสุด 17:00 น. ที่ 1.19 เท่า",
  "cluster.b4": "กลุ่มเย็นชัดมีสถานีรถไฟในรัศมี 300 ม. เฉลี่ย 0.48 แห่งต่อกล้อง",
  "cluster.note":
    "ค่า silhouette สูงสุด 0.28 ที่ 2 กลุ่ม และ 0.20 ที่ 3 กลุ่ม แปลว่ารูปแบบต่อเนื่องกันมากกว่าแยกขาด",

  "about.title": "ที่มาของข้อมูล",
  "about.lede":
    "แดชบอร์ดนี้สร้างจากตารางข้อมูล gold และผลวิเคราะห์ในคลังโค้ด E3-Embed/bkk-cctv-dsde โดยไม่แก้ไขข้อมูลต้นทาง",
  "about.data": "ข้อมูล",
  "about.dataDesc":
    "60,704 เฟรมจากกล้องวงจรปิด กทม. 99 จุด วันที่ 25–31 ส.ค. 2026 เวลา 06:00–21:00 น. ผลนับจากโมเดล YOLO26s ที่ปรับจูนบน GPU ที่ระดับความมั่นใจ 0.25 สำหรับจักรยานยนต์ และ 0.10 สำหรับรถยนต์ รถบัส รถบรรทุก ข้อมูลภายนอกที่ join ต่อกล้อง×ชั่วโมง: PM2.5 และฝนจาก Open-Meteo, เรื่องร้องเรียนจาก Traffy Fondue",
  "about.method": "การประมวลผล",
  "about.methodDesc":
    "นับกรอบที่จุดกึ่งกลางขอบล่างอยู่ในหรือบนขอบพื้นที่นับของแต่ละกล้อง ภาพที่พื้นที่นับไม่ตรงหรือภาพเสียถูกกันออก กล้อง 1815 ไม่มีผลนับ",
  "about.limits": "ข้อจำกัด",
  "about.limitsDesc":
    "ภาพนิ่งไม่ใช่ปริมาณรถที่ไหลผ่านต่อชั่วโมง ผลนับยังเป็นค่าทำนวณของโมเดล (MAE 2.51 คัน/ภาพ, bias −1.69) และข้อมูลครอบคลุมเพียงหนึ่งสัปดาห์",
  "about.repo": "คลังโค้ดต้นทาง",
  "about.figures": "กราฟประกอบรายงาน",
  "about.built": "แดชบอร์ดสร้างด้วย Next.js, Recharts และ Leaflet · เวลาไทย (ICT)",

  "about.pipelineTitle": "จากกล้องถึงแดชบอร์ด",
  "about.pipelineDesc": "ทุกตัวเลขในหน้านี้คำนวณจากไฟล์ที่บันทึกไว้ในคลังโค้ด",
  "about.p1": "ภาพต้นฉบับ",
  "about.p1d": "61,319 ภาพ จาก 100 กล้อง",
  "about.p2": "ตรวจคุณภาพ",
  "about.p2d": "ตัดภาพเสียและพื้นที่นับไม่ตรง 500 เฟรม",
  "about.p3": "นับรถ",
  "about.p3d": "YOLO26s fine-tuned · imgsz 640",
  "about.p4": "กรองในพื้นที่นับ",
  "about.p4d": "จุดกึ่งกลางขอบล่างต้องอยู่ในพื้นที่ถนน",
  "about.p5": "ตารางข้อมูล gold",
  "about.p5d": "images · camera_hour · cameras",
  "about.numbersTitle": "ตัวเลขสำคัญ",
  "about.n1": "ภาพทั้งหมดในชุดข้อมูล",
  "about.n2": "ภาพที่นับได้",
  "about.n3": "ภาพ ROI ไม่ตรง",
  "about.n4": "คิวตรวจทานโดยมนุษย์",
  "about.n5": "ค่าคลาดเคลื่อนเฉลี่ย",
  "about.n6": "Bias ของจำนวนรถ",
  "about.linksTitle": "เอกสารต้นทาง",
  "about.linksDesc": "รายละเอียดสัญญาข้อมูล วิธีประมวลผล และข้อจำกัดทั้งหมด",
  "about.linkData": "สัญญาข้อมูลและกฎการควบคุมคุณภาพ",
  "about.linkCv": "Computer vision pipeline",
  "about.linkInsights": "ข้อค้นพบและข้อจำกัด",
  "about.linkNotebook": "โน้ตบุ๊กวิเคราะห์การจราจร",
  "about.linkExternal": "ข้อมูลภายนอกและเวลา",
  "about.notTitle": "สิ่งที่แดชบอร์ดนี้ไม่แสดง",
  "about.notDesc":
    "ไม่มีภาพต้นฉบับ เพราะไฟล์ภาพไม่ได้เก็บไว้ในคลังโค้ด · ไม่มีข้อมูลเรียลไทม์ ชุดนี้เป็นภาพนิ่งหนึ่งสัปดาห์ · ไม่มีการพยากรณ์หรือจัดอันดับความรุนแรงของรถติด",
  "about.generated": "ข้อมูล JSON สร้างเมื่อ",

  "footer.source": "ข้อมูล: E3-Embed/bkk-cctv-dsde · ตาราง gold 25–31 ส.ค. 2026",
  "footer.note": "ผลนับจากโมเดล ยังไม่ผ่านการตรวจทานโดยมนุษย์ทั้งหมด",
  "footer.updated": "สร้างเมื่อ {d}",
  "footer.dataLabel": "ที่มา",
  "footer.periodLabel": "ช่วงข้อมูล",
  "footer.coverageLabel": "ความครอบคลุม",
  "footer.modelLabel": "โมเดล",
  "footer.sourceValue": "E3-Embed/bkk-cctv-dsde",
  "footer.periodValue": "25–31 ส.ค. 2026 · 06:00–21:00",
  "footer.coverageValue": "99 กล้อง · 60,204 ภาพ",
};

const en: Record<string, string> = {
  "brand.name": "BKK CCTV",
  "brand.sub": "Traffic observatory",
  "nav.overview": "Overview",
  "nav.map": "Camera map",
  "nav.insights": "Findings",
  "nav.about": "Data notes",
  "nav.compare": "Compare",
  "nav.skip": "Skip to main content",
  "nav.collapse": "Collapse sidebar",
  "nav.expand": "Expand sidebar",
  "cmd.title": "Quick search",
  "cmd.placeholder": "Search pages or cameras…",
  "cmd.pages": "Pages",
  "cmd.cameras": "Cameras",
  "cmd.empty": "No results",
  "cmd.hint": "↑↓ select · Enter open · Esc close",
  "cmd.open": "Quick search",
  "tour.start": "Tour",
  "tour.next": "Next",
  "tour.prev": "Back",
  "tour.done": "Done",
  "tour.skip": "Skip",
  "tour.step": "Step {n}/{m}",
  "compare.title": "Compare two cameras",
  "compare.lede": "Pick a pair of cameras to compare hourly rhythm, averages and peak hours.",
  "compare.cameraA": "Camera A",
  "compare.cameraB": "Camera B",
  "compare.hint": "Pick from the lists, or share a link with ?a= and ?b= in the URL.",
  "compare.hourly": "Vehicles per image, hour by hour",
  "compare.summary": "Per-camera summary",
  "theme.toLight": "Switch to daylight",
  "theme.toDark": "Switch to obsidian",
  "lang.switch": "Switch language",

  "common.camera": "Camera",
  "common.cameras": "cameras",
  "common.vehiclesPerImage": "veh/image",
  "common.vehicles": "vehicles",
  "common.hour": "hour",
  "common.hours": "hours",
  "common.cameraHours": "hrs",
  "common.images": "images",
  "common.counted": "Counted images",
  "common.average": "Average",
  "common.total": "total",
  "common.share": "share",
  "common.peak": "Peak",
  "common.low": "low",
  "common.mean": "mean",
  "common.median": "median",
  "common.day": "day",
  "common.week": "week",
  "common.all": "All",
  "common.noData": "No data",
  "common.source": "Source",
  "common.method": "Method",
  "common.more": "More",
  "common.back": "Back",
  "common.view": "View",
  "common.openCamera": "Open camera",
  "common.cluster": "Cluster",
  "common.lanes": "lanes",
  "common.close": "Close",

  "chart.car": "Cars",
  "chart.motorcycle": "Motorcycles",
  "chart.bus": "Buses",
  "chart.truck": "Trucks",
  "chart.total": "Total",
  "chart.vehicles": "veh/image",
  "chart.mean": "Mean",

  "overview.title": "Bangkok's streets in 60,204 frames",
  "overview.lede":
    "99 BMA CCTV cameras recorded 60,204 counted frames from 25–31 August 2026, 06:00–21:00. Every frame was vehicle-counted by a fine-tuned YOLO26s model.",
  "overview.meta": "25–31 AUG 2026 · 06:00–21:00 ICT",
  "overview.scope": "99 cameras · 7 days",
  "overview.model": "YOLO26s fine-tuned",
  "overview.filmstrip": "Density by day and hour",
  "overview.filmstripNote":
    "One cell = one camera-hour, averaged across cameras · 21:00 excluded (only one frame per camera)",
  "overview.hourlyHint": "The dot marks the busiest hour · vehicles per frame",
  "overview.qualityLine":
    "Data covers {n}% ({ok} camera-hours) · All findings live in",
  "overview.legendLow": "Fewer vehicles",
  "overview.legendHigh": "More vehicles",
  "overview.peakLabel": "Busiest hour",
  "overview.peakNote": "of the week, all cameras",
  "overview.quietLabel": "Quietest hour",
  "overview.quietNote": "of the week, all cameras",
  "overview.busiestLabel": "Camera seeing the most vehicles",
  "overview.busiestNote": "vehicles per image, week average",
  "overview.statCameras": "Cameras with data",
  "overview.statFrames": "Counted frames",
  "overview.statHours": "Camera-hours",
  "overview.statAverage": "Mean vehicles per image",
  "overview.statFramesNote": "of 60,704 frames (99.2%)",
  "overview.statHoursNote": "112 hours per camera",
  "overview.hoursPerCamera": "avg {n} hours per camera",
  "overview.coverageNote": "{n}% coverage",
  "overview.weekday": "Weekday",
  "overview.weekend": "Weekend",
  "overview.weekdayAvg": "Weekday average",
  "overview.weekendAvg": "Weekend average",
  "filter.title": "Filters",
  "filter.days": "Days",
  "filter.all": "All days",
  "filter.hours": "Hours",
  "filter.to": "to",
  "filter.reset": "Reset",
  "filter.note": "Numbers and charts below recompute for the filter, except the top-cameras table, which uses the whole week",
  "filter.empty": "No data in the selected range",
  "kpi.avg": "Vehicles per frame",
  "kpi.peak": "Busiest hour",
  "kpi.images": "Frames counted",
  "kpi.cameraHours": "Camera-hours",
  "kpi.vsWeek": "whole week {n}",
  "overview.hourlyTitle": "The rhythm of a day",
  "overview.hourlyDesc": "Mean vehicles per image, hour by hour",
  "overview.mixTitle": "Vehicle mix",
  "overview.mixDesc": "Share for the selected days and hours",
  "overview.dailyTitle": "Day by day",
  "overview.dailyDesc": "Saturday and Sunday clearly show fewer vehicles",
  "overview.topTitle": "Cameras seeing the most vehicles",
  "overview.topDesc": "Week average",
  "overview.clustersTitle": "Daily patterns of 99 cameras",
  "overview.clustersDesc": "K-means on camera-normalised profile shapes",
  "overview.qualityTitle": "Data quality",
  "overview.qualityDesc":
    "60,204 of 60,704 frames were counted (99.2%). The rest had a ROI mismatch or were unreadable. Camera 1815 was excluded entirely.",
  "overview.coverageOk": "Camera-hours passing checks",
  "overview.coverageNoImages": "No images that hour",
  "overview.coverageFlagged": "All images flagged",
  "overview.limitation":
    "Limitation: a still frame measures vehicles visible in the camera's road area, not hourly flow. Counts are model predictions (MAE 2.51 vehicles/image).",

  "map.title": "Map of 99 cameras",
  "map.lede": "Filter by daily pattern or search a site, then open any camera",
  "map.search": "Search camera name or ID",
  "map.filter": "Daily pattern",
  "map.all": "All",
  "map.volume": "Circle size = mean vehicles per image",
  "map.selected": "Selected camera",
  "map.noResult": "No cameras match that search",
  "map.showing": "Showing {n} cameras",
  "map.tiles": "Map © Esri · World Gray Canvas",
  "map.open": "Open camera",

  "camera.direction": "Direction",
  "camera.coords": "Coordinates",
  "camera.weekTitle": "One week at this camera",
  "camera.weekDesc": "Mean vehicles per image, hour by hour, against area PM2.5",
  "camera.partialHour": "21:00 omitted (one frame per camera)",
  "camera.hourTitle": "Hourly profile",
  "camera.hourDesc": "Averaged across all days, by vehicle type",
  "camera.rainTitle": "Rain versus dry",
  "camera.rainDesc": "Matched by hour of day and day type",
  "camera.poiTitle": "Surroundings",
  "camera.poiDesc": "Places within 300 metres",
  "camera.rail": "Rail station",
  "camera.bus": "Bus stop",
  "camera.school": "School",
  "camera.hospital": "Hospital",
  "camera.lanes": "Road lanes",
  "camera.peak": "Busiest hour",
  "camera.noRain": "Not enough rain hours to compare",
  "camera.rainSignificant": "Family-wise p {p}",
  "camera.rainNotSignificant": "Not significant (p {p})",
  "camera.rainWet": "Wet hours",
  "camera.rainDry": "Dry hours",
  "camera.rainDiff": "{v} vehicles/image difference",
  "camera.usableShare": "Usable share",
  "camera.notFound": "Camera not found",
  "camera.notFoundDesc": "That camera ID is not part of the 99-camera dataset.",
  "camera.weekdayAvg": "Hour-of-day average",
  "camera.hoursNote": "of 105 hours",
  "camera.weekTotal": "Week total",

  "ext.pmUnit": "PM2.5 (µg/m³)",
  "ext.axisLeft": "left axis",
  "ext.axisRight": "right axis",
  "ext.caveat":
    "PM2.5 is a gridded Open-Meteo model value, not a roadside sensor. The relationship is descriptive and compared within the same camera.",
  "ext.traffyCaveat":
    "Traffy Fondue counts citizen reports within 500 m over the whole week. The traffic category is assigned from keywords in the report text, so it is approximate.",
  "ext.panelTitle": "PM2.5 and complaints",
  "ext.panelDesc": "External data joined to this camera by camera id and hour",
  "ext.traffyLabel": "Traffy within 500 m",
  "ext.traffyValue": "reports ({n} traffic)",
  "ext.rhoLabel": "ρ vehicles vs PM2.5",
  "ext.rhoNote": "Spearman over {n} hours with both values",
  "ext.rhoNone": "Not enough data (needs at least {n} hours)",
  "ext.traffyMedian": "Median across cameras: {all} reports ({traffic} traffic)",
  "ext.sectionTag": "Supplementary",
  "ext.sectionTitle": "Traffic, PM2.5 and complaints",
  "ext.sectionDesc":
    "Two external sources joined to the camera-hour vehicle counts: PM2.5 from Open-Meteo Air Quality and citizen reports from Traffy Fondue within 500 m.",
  "ext.findingFlat":
    "The median within-camera ρ between vehicles and PM2.5 is {median}, positive at {pos} of {n} cameras, so no consistent relationship shows up this week.",
  "ext.findingTrend":
    "The median within-camera ρ between vehicles and PM2.5 is {median}, positive at {pos} of {n} cameras.",
  "ext.cityTitle": "City-wide hour-of-day profile",
  "ext.cityDesc": "Mean across all cameras for each hour of the day, whole week",
  "ext.rhoTitle": "Per-camera ρ distribution",
  "ext.rhoDesc": "Spearman ρ between vehicles per frame and hourly PM2.5 within each camera",
  "ext.rhoAxis": "cameras with at least {n} hours",
  "ext.traffyTitle": "Traffic complaints around cameras",
  "ext.traffyDesc": "The 5 cameras with the most traffic reports within 500 m",
  "ext.statRho": "Median ρ",
  "ext.statPositive": "Cameras with ρ > 0",
  "ext.statTraffy": "Traffy per camera (median)",
  "ext.pmRange": "PM2.5 ranged {lo}–{hi} µg/m³ over the week",
  "ext.reports": "reports",
  "ext.traffic": "traffic",
  "insights.title": "Four findings from one week",
  "insights.lede":
    "Read from 60,047 quality-checked images across 99 cameras, covering 10,100 of 11,200 camera-hours. A camera-hour enters the data when at least 3 images were counted in that hour.",
  "insights.note":
    "All findings are descriptive statistics from a single week, not forecasts. Counts carry model error.",
  "tidal.kicker": "Finding 1",
  "tidal.title": "Direction flips by hour, clearest at Big C Lat Phrao",
  "tidal.desc":
    "Every camera sees a different stretch of road, so counts are divided by that camera's own mean first. The chart then compares the two directions of one pair directly. Positive means direction A carries more vehicles than B.",
  "tidal.chartTitle": "Vehicles by direction and hour",
  "tidal.pair": "Camera pair",
  "tidal.swing": "Swing",
  "tidal.p": "p-value",
  "tidal.days": "Days matching the sign",
  "tidal.index": "Index",
  "tidal.high": "High",
  "tidal.low": "Low",
  "tidal.zero": "Balanced",
  "tidal.select": "Choose a camera pair",

  "rain.kicker": "Finding 2",
  "rain.title": "Rain versus vehicles: the median is near zero",
  "rain.desc":
    "Across 99 cameras, the median wet–dry difference sits near zero. Only Sao Chingcha passes a family-wise significance test (p < 0.05 across cameras).",
  "rain.chartTitle": "Top 10 wet − dry differences",
  "rain.median": "Median across all cameras",
  "rain.significant": "Family-wise p < 0.05",
  "rain.tested": "240 rain-label permutations",
  "rain.effect": "veh/image",
  "rain.wet": "Wet",
  "rain.dry": "Dry",
  "rain.note":
    "Negative means fewer vehicles in wet hours. Faded bars did not pass the family-wise test.",

  "lag.kicker": "Finding 3",
  "lag.title": "Travel lag on Ratchadaphisek differs by camera pair",
  "lag.desc":
    "Pearson r is measured from 15-minute mean counts on the five strongest camera pairs. All five peak at lag 0 or below, so flow along the travel direction is not established.",
  "lag.chartTitle": "Peak correlation by camera pair",
  "lag.max": "Peak r",
  "lag.zero": "r at lag 0",
  "lag.at": "lag {n} min",
  "lag.bins": "time bins",
  "lag.boundary": "Peak hits the search boundary",
  "lag.table": "All five pairs",
  "lag.upstream": "Upstream",
  "lag.downstream": "Downstream",

  "cluster.kicker": "Finding 4",
  "cluster.title": "Daily patterns fall into three groups",
  "cluster.desc":
    "Peak silhouette is 0.28 with two clusters and 0.20 with three. The pattern is a continuum rather than clean groups, yet three clusters still separate the strong evening peak from the mild one.",
  "cluster.chartTitle": "Hourly profiles",
  "cluster.profileUnit": "× camera mean",
  "cluster.members": "cameras",
  "cluster.rail": "Mean rail stations",
  "cluster.railUnit": "per camera",
  "cluster.mean": "Mean vehicles",
  "cluster.explore": "See this cluster on the map",
  "cluster.poiNote":
    "Station counts are descriptive; the same station is counted again for every camera within 300 m.",

  "tidal.b1":
    "Pair 136/137 at Big C Lat Phrao swings the most (0.62, p = 0.001). At 06:00 direction 137 sits at 62% of its camera mean; at 20:00 direction 136 sits at 84%.",
  "tidal.b2": "5 of 6 pairs swing more than chance would produce (p < 0.05).",
  "tidal.b3":
    "Raw imbalance misleads because cameras see different traffic volumes, so each count is divided by its own camera mean first.",
  "tidal.note":
    "Tested by permuting hour labels within pairs 1,000 times, using hours matched on at least 4 days.",

  "rain.b1": "Median wet − dry difference = −0.04 vehicles per image (−0.7%).",
  "rain.b2": "56% of cameras see fewer vehicles in wet hours, close to half.",
  "rain.b3":
    "Sao Chingcha is the only camera passing family-wise p = 0.029: 7.00 vehicles/image wet versus 11.67 dry.",
  "rain.b4":
    "Tested by shuffling whole rain days across all cameras within weekday/weekend strata, 240 permutations.",
  "rain.notSignificant": "Not family-wise significant",
  "rain.hoverHint": "Hover a bar for the camera name",

  "lag.b1": "All five pairs peak at zero or negative lag.",
  "lag.b2":
    "127 → 225 peaks at r = 0.340 at −15 minutes, close to r = 0.331 at zero, over 348 time bins.",
  "lag.b3": "The week does not establish that congestion propagates along the direction of travel.",
  "lag.note":
    "Pearson r from 15-minute mean counts, with the same reference bins for every lag in a pair.",

  "cluster.b1": "Morning peak: 25 cameras, highest at 07:00, 1.41× the camera mean.",
  "cluster.b2": "Strong evening: 21 cameras, highest at 17:00, 1.57×.",
  "cluster.b3": "Mild evening: 53 cameras, highest at 17:00, 1.19×.",
  "cluster.b4": "The strong-evening cluster averages 0.48 rail stations within 300 m per camera.",
  "cluster.note":
    "Peak silhouette is 0.28 at two clusters and 0.20 at three, so patterns form a continuum rather than clean groups.",

  "about.title": "Where the data comes from",
  "about.lede":
    "This dashboard is built from the gold tables and analysis outputs in the E3-Embed/bkk-cctv-dsde repository; the source data is unchanged.",
  "about.data": "Data",
  "about.dataDesc":
    "60,704 frames from 99 BMA CCTV cameras, 25–31 August 2026, 06:00–21:00. Counts come from a GPU fine-tuned YOLO26s at confidence 0.25 for motorcycles and 0.10 for cars, buses and trucks. External data joined per camera-hour: PM2.5 and rain from Open-Meteo, citizen reports from Traffy Fondue.",
  "about.method": "Processing",
  "about.methodDesc":
    "A detection counts when its bounding-box bottom-centre falls inside or on the camera ROI. ROI mismatches and unreadable frames are excluded; camera 1815 has no counts.",
  "about.limits": "Limitations",
  "about.limitsDesc":
    "A still frame is not hourly flow. Counts are model predictions (MAE 2.51 vehicles/image, bias −1.69), and the data covers one week only.",
  "about.repo": "Source repository",
  "about.figures": "Report figures",
  "about.built": "Built with Next.js, Recharts and Leaflet · Times in ICT",

  "about.pipelineTitle": "From camera to dashboard",
  "about.pipelineDesc": "Every number here is computed from files committed in the repository.",
  "about.p1": "Raw frames",
  "about.p1d": "61,319 images from 100 cameras",
  "about.p2": "Quality check",
  "about.p2d": "500 unreadable or ROI-mismatch frames removed",
  "about.p3": "Vehicle counting",
  "about.p3d": "YOLO26s fine-tuned · imgsz 640",
  "about.p4": "ROI filter",
  "about.p4d": "Bottom-centre of each box must fall on the road area",
  "about.p5": "Gold tables",
  "about.p5d": "images · camera_hour · cameras",
  "about.numbersTitle": "Key numbers",
  "about.n1": "Images in the dataset",
  "about.n2": "Counted images",
  "about.n3": "ROI-mismatch frames",
  "about.n4": "Human review queue",
  "about.n5": "Count MAE",
  "about.n6": "Count bias",
  "about.linksTitle": "Source documents",
  "about.linksDesc": "Data contracts, processing method and full limitations.",
  "about.linkData": "Data contract and QC rules",
  "about.linkCv": "Computer vision pipeline",
  "about.linkInsights": "Findings and limitations",
  "about.linkNotebook": "Traffic analysis notebook",
  "about.linkExternal": "External data and time",
  "about.notTitle": "What this dashboard does not show",
  "about.notDesc":
    "No source images: they are not stored in git. No live feed: this is one week of still frames. No forecasts and no congestion severity ranking.",
  "about.generated": "JSON data generated",

  "footer.source": "Source: E3-Embed/bkk-cctv-dsde · gold tables 25–31 Aug 2026",
  "footer.note": "Model counts; human review is not complete",
  "footer.updated": "Built {d}",
  "footer.dataLabel": "Source",
  "footer.periodLabel": "Period",
  "footer.coverageLabel": "Coverage",
  "footer.modelLabel": "Model",
  "footer.sourceValue": "E3-Embed/bkk-cctv-dsde",
  "footer.periodValue": "25–31 Aug 2026 · 06:00–21:00",
  "footer.coverageValue": "99 cameras · 60,204 frames",
};

const dictionaries: Record<Lang, Record<string, string>> = { th, en };

interface I18nContextValue {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

const I18nContext = createContext<I18nContextValue>({
  lang: "th",
  setLang: () => {},
  t: (key) => key,
});

const LANG_KEY = "bkk-cctv-lang";
const listeners = new Set<() => void>();
let cachedLang: Lang | null = null;

function readLang(): Lang {
  if (typeof window === "undefined") return "th";
  if (cachedLang) return cachedLang;
  const stored = window.localStorage.getItem(LANG_KEY);
  cachedLang = stored === "en" ? "en" : "th";
  return cachedLang;
}

function subscribeLang(onChange: () => void) {
  listeners.add(onChange);
  const onStorage = (event: StorageEvent) => {
    if (event.key === LANG_KEY) {
      cachedLang = null;
      onChange();
    }
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onStorage);
  };
}

function writeLang(lang: Lang) {
  cachedLang = lang;
  window.localStorage.setItem(LANG_KEY, lang);
  for (const listener of listeners) listener();
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const lang = useSyncExternalStore(subscribeLang, readLang, () => "th" as Lang);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    writeLang(l);
  }, []);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => {
      let value = dictionaries[lang][key] ?? th[key] ?? key;
      if (vars) {
        for (const [k, v] of Object.entries(vars)) {
          value = value.replaceAll(`{${k}}`, String(v));
        }
      }
      return value;
    },
    [lang],
  );

  const value = useMemo(() => ({ lang, setLang, t }), [lang, setLang, t]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  return useContext(I18nContext);
}
