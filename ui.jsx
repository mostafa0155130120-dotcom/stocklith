import { Order, barcode } from "./Order";
import {
  Receipt,
  ScanBarcode,
  ShoppingCart,
  SunMoon,
  Type,
  Volume2,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Crown,
  Search,
  ChevronLeft,
  House,
  Boxes,
  MessageCircle,
  History,
  Settings,
  TriangleAlert,
  Star,
  Plus,
  Minus,
  Camera,
  Mic,
  Send,
  ArrowRight,
  Disc,
  Lightbulb,
  Filter,
  Car,
  Wind,
  Zap,
  Cog,
  Wrench,
  Layers,
  Archive,
  Undo2,
  Heart,
  SquarePen,
  X,
  Clock,
  ChevronDown,
  Check,
  Lock,
  Trash2,
  Copy,
} from "lucide-react";
const mobile = location.port !== "18641" && location.port !== "18643";
const tabs = [
  "الرئيسية",
  "قطع الغيار",
  "المَلِك",
  "النواقص",
  "سجل التعديلات",
  "الإعدادات",
  "الفواتير والبيع",
];
const icons = [
  House,
  Boxes,
  MessageCircle,
  TriangleAlert,
  History,
  Settings,
  Receipt,
];
const categories = {
  الدبرياج: Disc,
  الإضاءة: Lightbulb,
  الفرامل: Disc,
  الفلاتر: Filter,
  العفشة: Wrench,
  الفتيس: Cog,
  "الصاج والهيكل": Car,
  الكهرباء: Zap,
  التبريد: Wind,
};
const money = (p) =>
  p ? Number(p).toLocaleString("en-US") + " ج" : "بدون سعر";
const name = (x) =>
  [x.name || "بدون اسم", x.brand, x.code].filter(Boolean).join(" • ");
async function api(path, data) {
  let r = await fetch(
    "/api/" + path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: data instanceof File ? data : JSON.stringify(data),
        },
  );
  let value = await r.json().catch(() => ({
    detail: "تعذر الاتصال. افتح البرنامج من الكمبيوتر وجرب تاني.",
  }));
  if (!r.ok) throw Error(value.detail || "راجع العملية");
  return value;
}
function photo(file, cb) {
  if (!file) return;
  const pic = new Image();
  pic.onload = () => {
    let canvas = document.createElement("canvas"),
      scale = Math.min(1, 900 / pic.width);
    canvas.width = pic.width * scale;
    canvas.height = pic.height * scale;
    canvas.getContext("2d").drawImage(pic, 0, 0, canvas.width, canvas.height);
    cb(canvas.toDataURL("image/jpeg", 0.81));
    URL.revokeObjectURL(pic.src);
  };
  pic.src = URL.createObjectURL(file);
}
function App() {
  const [order, O] = useState({ kind: "توريد", rows: [] }),
    [related, Y] = useState([]),
    [speak, VV] = useState(localStorage.malekSpeak !== "0");
  const [rate, setRate] = useState(Number(localStorage.rate || 1)),
    [talking, talk] = useState(false),
    [hands, handsMode] = useState(false),
    [wake, wakeMode] = useState(false);
  const [entitlement, license] = useState(null),
    [live, connected] = useState(false),
    [inbox, setInbox] = useState(""),
    [phoneRole, role] = useState("viewer"),
    [remember, trust] = useState(false);
  const [phoneCode, codeInput] = useState(""),
    [matching, matchCode] = useState(""),
    [pairError, pairProblem] = useState(""),
    [joining, joinBusy] = useState(false);
  const [audioError, audioProblem] = useState(""),
    [output, setOutput] = useState(localStorage.malekOutput || ""),
    [outputs, listOutputs] = useState([]),
    [replyFile, replyUrl] = useState(""),
    [latency, timing] = useState(null),
    [lastTurn, heard] = useState(""),
    [dictMode, modeChange] = useState(false),
    [waveform, waveformSet] = useState(Array(38).fill(0)),
    [lexicon, lex] = useState({}),
    [help, showHelp] = useState(false);
  const oneShot = useRef(false),
    pairSerial = useRef(0),
    voiceSerial = useRef(0),
    voiceText = useRef(""),
    lockSend = useRef(false);
  useEffect(
    () => () => {
      if (replyFile) URL.revokeObjectURL(replyFile);
    },
    [replyFile],
  );
  useEffect(() => {
    if (!talking) return;
    const t = setInterval(() => {
      const a = source.current?.meter;
      if (!a) return;
      const v = new Uint8Array(a.frequencyBinCount);
      a.getByteFrequencyData(v);
      waveformSet(Array.from({ length: 38 }, (_, i) => v[i * 2] / 245));
    }, 80);
    return () => clearInterval(t);
  }, [talking]);
  const loop = useRef(false),
    source = useRef(null),
    sound = useRef(null),
    runId = useRef(0),
    startListening = useRef(),
    askRef = useRef(),
    lastPhoto = useRef(0);
  startListening.current = voice;
  askRef.current = ask;
  function resumeLoop() {
    setTimeout(() => {
      if (
        loop.current &&
        currentTab.current === 2 &&
        !source.current &&
        recorder.current?.state !== "recording"
      )
        startListening.current();
    }, 480);
  }
  function unlockAudio() {
    try {
      if (!sound.current || sound.current.state === "closed")
        sound.current = new (
          window.AudioContext || window.webkitAudioContext
        )();
      sound.current.resume();
    } catch {}
  }
  function mute() {
    ++runId.current;
    window.speechSynthesis?.cancel();
    if (source.current) {
      source.current.onended = null;
      source.current.stop();
      source.current = null;
    }
    talk(false);
  }
  function finishVoice() {
    ++voiceSerial.current;
    oneShot.current = false;
    loop.current = false;
    handsMode(false);
    mute();
    if (recorder.current?.state === "recording") {
      recorder.current.ondataavailable = null;
      recorder.current.discard = true;
      recorder.current.stop();
    }
  }

  const [savedOrder, arrange] = useState(
    JSON.parse(localStorage.categories || "[]"),
  );
  const [compact, group] = useState(false);
  function quick(kind = "توريد", rows = []) {
    O({ kind, rows });
    go(6);
  }
  function theme(key) {
    localStorage[key] = document.body.classList.toggle(key) ? "on" : "off";
  }
  const [link, setLink] = useState(""),
    [recording, setRecording] = useState(false),
    [decoding, setDecoding] = useState(false);
  const [level, setLevel] = useState(0),
    [mics, setMics] = useState([]),
    [mic, setMic] = useState(localStorage.malekMic || ""),
    [previewAudio, audioUrl] = useState(""),
    [dictation, dictate] = useState(null),
    [status, setStatus] = useState(null),
    [pairing, pairBusy] = useState(false);
  const recTimer = useRef(),
    meter = useRef(),
    currentTab = useRef(),
    draft = useRef("");
  useEffect(() => {
    if (mobile) return;
    let active = true;
    async function check() {
      try {
        const data = await api("pair-status");
        if (!active) return;
        setStatus(data);
        if (!data.active) setLink("");
      } catch {}
    }
    check();
    const timer = setInterval(check, 2000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [link]);
  useEffect(
    () => () => {
      if (previewAudio) URL.revokeObjectURL(previewAudio);
    },
    [previewAudio],
  );
  const recorder = useRef(),
    approval = useRef(null);
  const [undoEvent, UE] = useState(null);
  const [tab, T] = useState(0),
    [info, I] = useState(null),
    [results, R] = useState({ items: [] }),
    [filters, F] = useState({}),
    [dialog, D] = useState(null),
    [notice, N] = useState(""),
    [line, L] = useState(""),
    [messages, M] = useState([]),
    [busy, B] = useState(false),
    [saving, S] = useState(false),
    [locked, K] = useState(false),
    [recent, U] = useState(JSON.parse(localStorage.recent || "[]")),
    [all, A] = useState(false);
  const bottom = useRef(),
    timer = useRef(),
    context = useRef([]),
    seq = useRef(0);
  useEffect(() => {
    for (const key of ["darkMode", "largeMode"])
      document.body.classList.toggle(key, localStorage[key] === "on");
    const shortcuts = (e) => {
      if (e.key === "Escape") D(null);
      if (e.ctrlKey && e.key.toLowerCase() === "k") {
        e.preventDefault();
        go(1);
        setTimeout(() => document.querySelector(".search input")?.focus(), 100);
      }
    };
    window.addEventListener("keydown", shortcuts);
    return () => window.removeEventListener("keydown", shortcuts);
  }, []);
  useEffect(() => {
    if (!info || locked || live) return;
    const timer = setInterval(async () => {
      try {
        const [n, m] = await api("version");
        if (m !== (info.history[0]?.id || 0) || n !== info.embeddings)
          refresh();
      } catch {}
    }, 4500);
    return () => clearInterval(timer);
  }, [info, locked, live]);
  useEffect(() => {
    if (!info || locked) return;
    let ended = false,
      socket,
      timer;
    function connect() {
      socket = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/live",
      );
      socket.onopen = () => connected(true);
      socket.onmessage = async (e) => {
        const [n, v, count] = JSON.parse(e.data);
        if (v !== (info.history[0]?.id || 0) || n !== info.embeddings) {
          if (info.role === "manager") refresh();
          else if (socket.received) refresh();
        }
        socket.received = true;
        if (!mobile && count > lastPhoto.current) {
          lastPhoto.current = count;
          try {
            const box = await api("inbox");
            setInbox(box.photo || "");
          } catch {}
        }
      };
      socket.onclose = (event) => {
        if (!ended && mobile && event.code === 1008) {
          finishVoice();
          connected(false);
          context.current = [];
          approval.current = null;
          go(0);
          I(null);
          M([]);
          R({ items: [] });
          notify("الربط اتقفل. امسح كود جديد");
          return;
        }
        if (ended) return;
        connected(false);
        timer = setTimeout(connect, 2800);
      };
    }
    connect();
    return () => {
      ended = true;
      clearTimeout(timer);
      socket.close();
    };
  }, [info, locked]);
  function notify(text) {
    N(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => N(""), 5200);
  }
  const refreshSeq = useRef(0);
  async function refresh(first = false) {
    const version = ++refreshSeq.current;
    try {
      let i = await api("info");
      if (version !== refreshSeq.current) return;
      I(i);
      document.title = i.shop.name;
      document.documentElement.style.setProperty("--shop", i.shop.color);
      K(false);
      if (first) {
        M(i.chats);
        context.current = i.chats.at(-1)?.ids || [];
      }
    } catch (e) {
      if (mobile) pairProblem(e.message);
      else if (e.message === "اكتب كلمة المرور") K(true);
      else notify(e.message);
    }
  }
  useEffect(() => {
    async function start() {
      if (!mobile) {
        const state = await api("license");
        license(state);
        if (!state.active) return;
      }
      const ticket = location.hash.split("#pair=")[1];
      if (ticket) {
        await joinPair({ ticket });
        return;
      }
      await refresh(true);
    }
    start().catch((e) => notify(e.message));
  }, []);
  useEffect(() => {
    if (!info || tab === 2) return;
    const id = ++seq.current;
    const t = setTimeout(
      () =>
        api("search", { ...filters, limit: tab === 0 ? 6 : 25 })
          .then((res) => {
            if (id === seq.current) R(res);
          })
          .catch((e) => notify(e.message)),
      140,
    );
    return () => clearTimeout(t);
  }, [filters, info, tab]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages, tab, busy]);
  function go(t, f = {}) {
    T(t);
    F(t === 3 ? { mode: "ناقص" } : f);
    D(null);
    window.scrollTo(0, 0);
  }
  function update(changes) {
    F({ ...filters, ...changes, offset: 0 });
  }
  function open(x) {
    Y([]);
    api("related", { id: x.id })
      .then(Y)
      .catch(() => Y([]));
    approval.current = null;
    context.current = [x.id];
    let arr = [x.id, ...recent.filter((id) => id !== x.id)].slice(0, 12);
    localStorage.recent = JSON.stringify(arr);
    U(arr);
    D({ detail: x });
  }
  async function save(x, op, data = {}) {
    if (saving) return;
    S(true);
    try {
      let e = await api("change", { id: x?.id, rev: x?.rev, op, ...data });
      if (info.role === "manager") UE(e);
      D(null);
      notify(
        "تم " + op + " • " + e.after.name + " • الرصيد " + (e.after.qty ?? "؟"),
      );
      context.current = [e.after.id];
      approval.current = null;
      M((prev) =>
        prev.map((m) => ({
          ...m,
          items: m.items?.map((p) => (p.id === e.after.id ? e.after : p)),
        })),
      );
      await refresh();
    } catch (e) {
      alert(e.message);
      refresh();
    } finally {
      S(false);
    }
  }
  function undo(e) {
    if (e?.group) {
      if (confirm("ترجع العملية بالكامل؟"))
        api("revert", { group: e.group })
          .then(() => refresh())
          .catch((err) => notify(err.message));
      return;
    }
    if (e && confirm("ترجع حركة " + e.op + " على " + name(e.after) + "؟"))
      save(e.after, "تراجع", { event: e.id });
  }
  useEffect(() => {
    currentTab.current = tab;
    if (tab !== 2) finishVoice();
    if (tab !== 2 && recorder.current?.state === "recording")
      recorder.current.stop();
  }, [tab]);
  useEffect(() => {
    draft.current = line;
  }, [line]);
  async function ask(text, byVoice = false) {
    if (lockSend.current) return;
    if (!byVoice && speak) unlockAudio();
    if (busy || decoding || recording || !text.trim()) return;
    lockSend.current = true;
    dictate(null);
    audioUrl("");
    L("");
    B(true);
    M((prev) => [...prev, { text }]);
    try {
      const m = await api("chat", {
        text,
        context: context.current,
        token: approval.current,
      });
      approval.current = m.token || null;
      if (m.changed) await refresh();
      if (m.batch) quick("أوامر", m.batch);
      if (currentTab.current === 2 && (speak || loop.current || byVoice))
        read(
          m.answer +
            (m.token && loop.current ? " قول أكّد العملية، أو إلغاء." : ""),
        );
      context.current = m.ids;
      M((prev) => [...prev.slice(0, -1), m]);
      if (m.op === "إضافة") D({ edit: m.draft });
    } catch (e) {
      notify(e.message);
    } finally {
      lockSend.current = false;
      B(false);
    }
  }
  async function read(text) {
    mute();
    unlockAudio();
    audioProblem("");
    replyUrl("");
    voiceText.current = text;
    const id = runId.current;
    talk(true);
    try {
      const r = await fetch("/api/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!r.ok) throw Error((await r.json()).detail);
      const ac = sound.current;
      const raw = await r.arrayBuffer();
      if (id !== runId.current) return;
      replyUrl(URL.createObjectURL(new Blob([raw], { type: "audio/wav" })));
      if (output && ac?.setSinkId)
        try {
          await ac.setSinkId(output);
        } catch {
          setOutput("");
          localStorage.removeItem("malekOutput");
        }
      const buffer = await ac.decodeAudioData(raw);
      if (ac.state !== "running")
        await Promise.race([
          ac.resume(),
          new Promise((done) => setTimeout(done, 800)),
        ]);
      if (id !== runId.current) return;
      if (ac.state !== "running") throw Error("اضغط اسمع الرد لتفعيل السماعة");
      const node = ac.createBufferSource();
      node.buffer = buffer;
      node.playbackRate.value = rate;
      const monitor = ac.createAnalyser();
      monitor.fftSize = 512;
      node.meter = monitor;
      node.connect(monitor);
      monitor.connect(ac.destination);
      node.onended = () => {
        if (id === runId.current) {
          source.current = null;
          talk(false);
          resumeLoop();
        }
      };
      source.current = node;
      node.start();
    } catch (err) {
      if (id === runId.current) {
        const local = window.speechSynthesis
          ?.getVoices()
          .find((v) => v.localService && v.lang.startsWith("ar"));
        if (local) {
          const u = new SpeechSynthesisUtterance(text);
          u.voice = local;
          u.lang = local.lang;
          u.rate = rate;
          u.onend = () => {
            if (id === runId.current) {
              talk(false);
              resumeLoop();
            }
          };
          u.onerror = () => {
            if (id === runId.current) {
              finishVoice();
              audioProblem("الصوت مش متاح. جرّب اختبار السماعة.");
            }
          };
          speechSynthesis.speak(u);
          return;
        }
        finishVoice();
        audioProblem(err.message || "افتح الرد الصوتي من المشغّل");
      }
    }
  }
  function choose(x, m) {
    if (m.op === "اسم") {
      open(x);
      return;
    }
    if (["زيادة", "خصم", "سعر"].includes(m.op))
      D({ change: x, op: m.op, n: m.n, price: m.price });
    else open(x);
  }
  const voiceFile = useRef();
  async function decodeSpeech(blob) {
    const epoch = voiceSerial.current;
    if (!blob || decoding || busy) return;
    if (blob.size > 10000000) return notify("اختار تسجيل أصغر من ١٠ ميجا");
    dictate(null);
    audioUrl(URL.createObjectURL(blob));
    setDecoding(true);
    const decoder = new AudioContext();
    try {
      const audio = await decoder.decodeAudioData(await blob.arrayBuffer());
      if (audio.duration > 30) throw Error("اختار تسجيل مدته أقل من ٣٠ ثانية");
      const ctx = new OfflineAudioContext(
        1,
        Math.ceil(audio.duration * 16000),
        16000,
      );
      const source = ctx.createBufferSource();
      source.buffer = audio;
      source.connect(ctx.destination);
      source.start();
      const samples = (await ctx.startRendering()).getChannelData(0);
      const buffer = new ArrayBuffer(44 + samples.length * 2);
      const out = new DataView(buffer);
      function write(at, word) {
        [...word].forEach((c, i) => out.setUint8(at + i, c.charCodeAt(0)));
      }
      write(0, "RIFF");
      write(8, "WAVEfmt ");
      write(36, "data");
      for (const [at, v] of [
        [4, buffer.byteLength - 8],
        [16, 16],
        [24, 16000],
        [28, 32000],
        [40, buffer.byteLength - 44],
      ])
        out.setUint32(at, v, true);
      for (const [at, v] of [
        [20, 1],
        [22, 1],
        [32, 2],
        [34, 16],
      ])
        out.setUint16(at, v, true);
      samples.forEach((v, i) =>
        out.setInt16(44 + 2 * i, Math.max(-1, Math.min(1, v)) * 32767, true),
      );
      const result = await api(
        "voice",
        new File([buffer], "audio.wav", { type: "audio/wav" }),
      );
      if (currentTab.current !== 2 || epoch !== voiceSerial.current) return;
      timing(result.seconds);
      heard(result.text);
      if (loop.current || oneShot.current) {
        const once = oneShot.current;
        oneShot.current = false;
        const spoken = result.text.replace(/[،.؟!]/g, "").trim();
        const key = spoken
          .replace(/[إأآ]/g, "ا")
          .replace(/ّ/g, "")
          .replace(/ة/g, "ه");
        if (
          !once &&
          wake &&
          !approval.current &&
          !/^يا ?(?:ال)?ملك/.test(key)
        ) {
          notify("ابدأ كلامك ب يا ملك");
          resumeLoop();
          return;
        }
        if (
          approval.current &&
          /^(ايوه|ايوا|اكد|تمام|ماشي|موافق|اه|نفذ|اوك)$/.test(key)
        ) {
          read("عشان أغير الرصيد، قول أكّد العملية أو إلغاء");
          return;
        }
        if (
          approval.current &&
          !/^(اكد العمليه|الغاء|الغي|لا|بلاش|قصدي .+|لا .+)$/.test(key)
        ) {
          read("قول أكّد العملية، أو إلغاء");
          return;
        }
        setTimeout(() => {
          if ((once || loop.current) && epoch === voiceSerial.current)
            askRef.current(key === "اكد العمليه" ? "أكد" : spoken, true);
        }, 160);
        return;
      }
      dictate(result);
      if (!draft.current.trim()) L(result.text);
      notify("راجع الكلام قبل الإرسال");
    } catch (err) {
      if (epoch === voiceSerial.current) {
        finishVoice();
        audioProblem(err.message || "مسمعتش كويس، جرّب تاني");
      }
    } finally {
      decoder.close();
      setDecoding(false);
    }
  }
  async function voice() {
    if (recording) {
      recorder.current.stop();
      return;
    }
    audioProblem("");
    unlockAudio();
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
      return voiceFile.current.click();
    try {
      mute();
      let stream;
      const options = {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      };
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: mic ? { ...options, deviceId: { exact: mic } } : options,
        });
      } catch (e) {
        if (
          !mic ||
          (e.name !== "OverconstrainedError" && e.name !== "NotFoundError")
        )
          throw e;
        setMic("");
        localStorage.removeItem("malekMic");
        stream = await navigator.mediaDevices.getUserMedia({ audio: options });
      }
      if (currentTab.current !== 2 || recorder.current?.state === "recording") {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      try {
        audioUrl("");
        dictate(null);
        const ac = new AudioContext(),
          analyser = ac.createAnalyser();
        ac.createMediaStreamSource(stream).connect(analyser);
        let noise = 0.006,
          voiced = 0,
          last = 0;
        const frame = new Float32Array(analyser.fftSize);
        meter.current = setInterval(() => {
          analyser.getFloatTimeDomainData(frame);
          const levelRms = Math.sqrt(
            frame.reduce((a, v) => a + v * v, 0) / frame.length,
          );
          waveformSet((a) => [...a.slice(1), Math.min(1, levelRms * 13)]);
          if (loop.current || oneShot.current) {
            const rms = Math.sqrt(
              frame.reduce((sum, v) => sum + v * v, 0) / frame.length,
            );
            if (!voiced || rms < noise)
              noise = 0.89 * noise + 0.11 * Math.min(0.03, rms);
            if (rms > Math.max(0.006, Math.min(0.042, noise * 1.9))) {
              voiced++;
              last = performance.now();
            }
            if (
              voiced >= 3 &&
              performance.now() - last > 1050 &&
              rec.state === "recording"
            )
              rec.stop();
          }
          setLevel(
            Math.min(
              100,
              Math.round(
                Math.sqrt(frame.reduce((n, x) => n + x * x, 0) / frame.length) *
                  650,
              ),
            ),
          );
        }, 85);
        const rec = new MediaRecorder(stream);
        const chunks = [];
        rec.ondataavailable = (e) => chunks.push(e.data);
        rec.onstop = async () => {
          stream.getTracks().forEach((t) => t.stop());
          clearInterval(meter.current);
          clearTimeout(recTimer.current);
          ac.close();
          setLevel(0);
          setRecording(false);
          if (currentTab.current !== 2) return;
          if (rec.discard) return;
          const blob = new Blob(chunks, { type: rec.mimeType });
          await decodeSpeech(blob);
        };
        recorder.current = rec;
        rec.start();
        setRecording(true);
        navigator.mediaDevices
          .enumerateDevices()
          .then((ds) => {
            setMics(ds.filter((d) => d.kind === "audioinput"));
            listOutputs(ds.filter((d) => d.kind === "audiooutput"));
          })
          .catch(() => {});
        recTimer.current = setTimeout(() => {
          if (rec.state === "recording") rec.stop();
        }, 25000);
      } catch (e) {
        clearInterval(meter.current);
        stream.getTracks().forEach((t) => t.stop());
        throw e;
      }
    } catch {
      finishVoice();
      notify("فعّل إذن الميكروفون من المتصفح");
    }
  }
  async function joinPair(credentials) {
    const current = ++pairSerial.current;
    joinBusy(true);
    pairProblem("");
    try {
      let v = await api("pair", credentials);
      const secret = v.poll;
      while (!v.paired) {
        matchCode(v.match);
        await new Promise((done) => setTimeout(done, 1100));
        if (current !== pairSerial.current) return;
        v = await api("pair", { poll: secret });
      }
      if (current !== pairSerial.current) return;
      history.replaceState(null, "", "/");
      matchCode("");
      codeInput("");
      go(0);
      await refresh(true);
    } catch (e) {
      matchCode("");
      pairProblem(e.message);
    } finally {
      if (current === pairSerial.current) joinBusy(false);
    }
  }
  async function pair(renew = false, add = false) {
    if (pairing) return;
    pairBusy(true);
    try {
      const data = await api("mobile", {
        start: add || renew || !link,
        role: phoneRole,
        remember,
        renew,
      });
      setStatus(data.link ? data : null);
      setLink(data.link || "");
    } catch (e) {
      notify(e.message);
    } finally {
      pairBusy(false);
    }
  }
  async function upload(file, mode) {
    if (!file) return;
    if (
      mode === "restore" &&
      !confirm("استبدال البيانات الحالية بالنسخة؟ هتتحفظ نسخة قبل الاسترجاع.")
    )
      return;
    try {
      notify("جاري قراءة الملف…");
      let r = await api("upload/" + mode, file);
      N("");
      if (mode === "restore") {
        localStorage.removeItem("recent");
        U([]);
        await refresh(true);
        notify("تم الاسترجاع");
      } else D({ preview: r });
    } catch (e) {
      notify(e.message);
    }
  }
  async function login(e) {
    e.preventDefault();
    try {
      await api("login", Object.fromEntries(new FormData(e.target)));
      refresh(true);
      notify("تم الحفظ");
    } catch (e) {
      alert(e.message);
    }
  }
  const password = (
    <form onSubmit={login} className="panel stack">
      <Lock />
      <h2>ملك الياباني</h2>
      <input
        name="password"
        type="password"
        placeholder={locked ? "كلمة المرور" : "كلمة المرور الحالية لو موجودة"}
      />
      {!locked && (
        <input
          name="new"
          type="password"
          placeholder="كلمة مرور جديدة"
          minLength={6}
          required
        />
      )}
      <button className="green">{locked ? "دخول" : "حفظ كلمة المرور"}</button>
    </form>
  );
  if (entitlement && !entitlement.active)
    return (
      <div className="center">
        <div className="panel stack">
          <h2>تفعيل ملك</h2>
          <p>كود الجهاز</p>
          <code>{entitlement.machine}</code>
          <label>
            اختار ملف الرخصة
            <input
              type="file"
              accept=".json"
              onChange={async (e) => {
                try {
                  await api(
                    "activate",
                    JSON.parse(await e.target.files[0].text()),
                  );
                  location.reload();
                } catch (err) {
                  notify(err.message);
                }
              }}
            />
          </label>
          {notice}
        </div>
      </div>
    );
  if (locked) return <div className="center">{password}</div>;
  if (!info && mobile)
    return (
      <main className="connectPage">
        <div className="joinCard">
          <Crown />
          <strong>ملك الياباني</strong>
          <h2>
            {matching ? "مستني موافقة الكمبيوتر" : "اربط الموبايل بالمحل"}
          </h2>
          {matching ? (
            <>
              <p>اتأكد إن نفس الرقم ظاهر على الكمبيوتر واضغط «موافقة» هناك.</p>
              <b className="pairNumber">{matching}</b>
              <button
                onClick={() => {
                  ++pairSerial.current;
                  joinBusy(false);
                  matchCode("");
                  history.replaceState(null, "", "/");
                }}
              >
                إلغاء
              </button>
            </>
          ) : (
            <>
              <p>
                من الكمبيوتر افتح ربط الموبايل. اكتب الست أرقام الظاهرة جنب
                المربع.
              </p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  joinPair({ code: phoneCode });
                }}
              >
                <input
                  className="codeInput"
                  aria-label="كود الاتصال"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="------"
                  value={phoneCode}
                  onChange={(e) =>
                    codeInput(e.target.value.replace(/[^0-9٠-٩]/g, ""))
                  }
                />
                <button
                  className="green"
                  disabled={joining || phoneCode.length !== 6}
                >
                  طلب الاتصال
                </button>
              </form>
              <button onClick={() => refresh(true)}>
                إعادة الاتصال بجهاز موثوق
              </button>
            </>
          )}
          {(pairError || notice) && (
            <p className="voiceProblem">{pairError || notice}</p>
          )}
        </div>
      </main>
    );
  if (!info)
    return (
      <div className="center">
        {notice ||
          (mobile ? "امسح كود الربط من الإعدادات" : "بنجهز قطع الغيار…")}
      </div>
    );
  function card(x) {
    const Icon = categories[x.cat] || Layers;
    return (
      <article key={x.id}>
        <button className="product" onClick={() => open(x)}>
          {x.photo ? (
            <img src={x.photo} />
          ) : (
            <span className="tile">
              <Icon />
            </span>
          )}
          <span>
            <strong>{x.name || "اسم ناقص"}</strong>
            <small>
              {x.brand} {x.code || "#" + x.id}{" "}
              {x.semantic
                ? " • قريب في المعنى"
                : x.similar
                  ? " • اسم مشابه"
                  : ""}{" "}
              {x.place ? " • " + x.place : ""}
            </small>
          </span>
        </button>
        <b>{money(x.price)}</b>
        <span className={"pill " + (!x.qty ? "empty" : x.qty < 3 ? "low" : "")}>
          {x.qty == null ? "مراجعة" : x.qty === 0 ? "نفد" : x.qty + " متاح"}
        </span>
        <div className="flex adjust">
          <button
            aria-label="زيادة واحدة"
            disabled={info.role !== "manager" || saving || x.qty == null}
            onClick={() => save(x, "زيادة", { n: 1 })}
          >
            <Plus />
          </button>
          <b>{x.qty ?? "؟"}</b>
          <button
            aria-label="خصم واحدة"
            disabled={info.role === "viewer" || saving || !x.qty}
            onClick={() => save(x, "خصم", { n: 1 })}
          >
            <Minus />
          </button>
        </div>
        <button
          aria-label="مفضلة"
          disabled={info.role !== "manager"}
          className="plain"
          onClick={() => save(x, "مفضلة")}
        >
          <Star
            color={x.fav ? "#df930c" : "#889697"}
            fill={x.fav ? "#ffcb51" : "none"}
          />
        </button>
      </article>
    );
  }
  const search = (
    <div className="search flex">
      <Search />
      <input
        value={filters.q || ""}
        onChange={(e) => update({ q: e.target.value })}
        placeholder="اكتب اسم القطعة أو الكود أو العربية…"
        onKeyDown={(e) => {
          if (e.key === "Enter") go(1, filters);
        }}
      />
      {filters.q && (
        <button className="plain" onClick={() => update({ q: "" })}>
          <X />
        </button>
      )}
      <label className="camera" title="باركود">
        <ScanBarcode />
        <input
          hidden
          type="file"
          accept="image/*"
          capture="environment"
          onChange={(e) => barcode(e.target.files[0], (q) => go(1, { q }))}
        />
      </label>
      <label className="camera" title="اقرأ الكود من صورة">
        <Camera />
        <input
          hidden
          type="file"
          accept="image/*"
          capture="environment"
          onChange={(e) =>
            photo(e.target.files[0], async (p) => {
              notify("بقرأ الكود من الصورة…");
              try {
                let r = await api("scan", { photo: p });
                if (r.code) go(1, { q: r.code });
                notify(r.code || "صوّر الكود بشكل أوضح");
              } catch (err) {
                notify(err.message);
              }
            })
          }
        />
      </label>
      <button className="green" onClick={() => go(1, filters)}>
        بحث
      </button>
    </div>
  );
  const fields = {
    name: "اسم القطعة",
    cat: "القسم",
    sub: "القسم الفرعي",
    code: "الكود",
    brand: "النوع والماركة",
    origin: "بلد المنشأ",
    vehicle: "العربية",
    price: "السعر بالجنيه",
    qty: "الرصيد",
    minimum: "حد التنبيه",
    place: "الرف",
    barcode: "باركود",
    fits: "عربيات متوافقة مؤكدة",
    alternatives: "أكواد بديلة بفواصل",
    alias: "أسماء تانية للبحث",
    note: "ملاحظات",
  };
  function editor(x) {
    return (
      <form
        className="grid"
        onSubmit={(e) => {
          e.preventDefault();
          let item = Object.fromEntries(new FormData(e.target));
          for (let k of ["price", "qty"])
            item[k] = item[k] === "" ? null : +item[k];
          item.photo = x.photo || "";
          save(x, x.id ? "تعديل" : "إضافة", { item });
        }}
      >
        {Object.entries(fields).map(([k, title]) => (
          <label key={k} className={k === "name" ? "wide" : ""}>
            {title}
            <input
              type={["price", "qty", "minimum"].includes(k) ? "number" : "text"}
              min="0"
              step={k === "price" ? ".01" : 1}
              required={["name", "cat"].includes(k)}
              defaultValue={x[k] ?? (k === "minimum" ? 2 : "")}
              name={k}
              list={"list" + k}
            />
            <datalist id={"list" + k}>
              {(k === "sub"
                ? [...new Set(Object.values(info.subs).flat())]
                : info[k]?.slice?.(0, 500) || []
              ).map((s) => (
                <option key={s} value={s} />
              ))}
            </datalist>
          </label>
        ))}
        <label className="wide">
          {x.photo ? "تغيير الصورة" : "صورة القطعة"}
          <input
            type="file"
            accept="image/*"
            onChange={(e) =>
              photo(e.target.files[0], (p) => D({ edit: { ...x, photo: p } }))
            }
          />
        </label>
        <button disabled={saving} className="green wide">
          حفظ
        </button>
      </form>
    );
  }
  function modal() {
    const { detail: x, edit, change, preview, op } = dialog;
    if (dialog.images)
      return (
        <div className="stack">
          <h2>أقرب صور للتأكد</h2>
          {dialog.images.map(card)}
        </div>
      );
    if (edit)
      return (
        <>
          <h2>{edit.id ? "تعديل القطعة" : "قطعة جديدة"}</h2>
          {editor(edit)}
        </>
      );
    if (preview)
      return (
        <>
          <h2>مراجعة الاستيراد</h2>
          <p>
            {preview.count} سجل جديد • تجاهلنا {preview.skipped} تكرار محتمل
          </p>
          {preview.examples.map((v, i) => (
            <p key={i}>{name(v)}</p>
          ))}
          <button
            className="green"
            disabled={!preview.count}
            onClick={async () => {
              try {
                await api("import", { token: preview.token });
                go(1);
                refresh();
                notify("تم الاستيراد");
              } catch (e) {
                alert(e.message);
              }
            }}
          >
            إضافة الجديد فقط
          </button>
        </>
      );
    if (change)
      return (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            save(change, op, {
              n: +e.target.elements.amount.value,
              price: +e.target.elements.cost.value,
            });
          }}
        >
          <h2>
            {op} • {name(change)}
          </h2>
          <p>
            الرصيد {change.qty ?? "؟"} • {money(change.price)}
          </p>
          <label hidden={op === "سعر"}>
            الكمية
            <input
              name="amount"
              type="number"
              required
              min="1"
              defaultValue={dialog.n || 1}
            />
          </label>
          <label>
            سعر جديد لو مطلوب
            <input
              name="cost"
              type="number"
              step=".01"
              min=".01"
              required={op === "سعر"}
              defaultValue={dialog.price || ""}
            />
          </label>
          <button className="green" disabled={saving}>
            تأكيد {op}
          </button>
        </form>
      );
    return (
      <div className="stack">
        <h2>{x.name || "اسم ناقص"}</h2>
        {x.photo && <img className="big" src={x.photo} />}
        <p>
          {x.cat} / {x.sub} · #{x.id}
        </p>
        <h3>
          {money(x.price)} · الرصيد {x.qty ?? "غير محدد"}
        </h3>
        <p>
          {[x.code, x.brand, x.origin, x.vehicle, x.place, x.alias, x.note]
            .filter(Boolean)
            .join(" • ")}
        </p>
        <small>
          المصدر {x.source} · {x.method} {x.review}
        </small>
        <p>
          {x.fits && "توافق مسجل • " + x.fits}{" "}
          {x.alternatives && "بدائل • " + x.alternatives}
        </p>
        {related.length > 0 && (
          <details>
            <summary>أنواع وأكواد مرتبطة ({related.length})</summary>
            {related.map((v) => (
              <button key={v.id} onClick={() => open(v)}>
                {v.reason} • {name(v)} • {money(v.price)} • {v.qty ?? "؟"}
              </button>
            ))}
          </details>
        )}
        {info.role === "seller" && (
          <button onClick={() => D({ change: x, op: "خصم" })}>خصم كمية</button>
        )}
        {info.role === "manager" && (
          <>
            <details className="labelPreview">
              <summary>طباعة كود القطعة</summary>
              <div className="printPart">
                <b>{info.shop.name}</b>
                <QRCodeSVG value={"#" + x.id} size={180} marginSize={4} />
                <span>
                  {name(x)} • #{x.id}
                </span>
              </div>
              <button onClick={() => window.print()}>طباعة الملصق</button>
            </details>
            <button onClick={() => quick("بيع", [{ item: x, qty: 1 }])}>
              <ShoppingCart />
              بيع سريع
            </button>
            <div className="flex wrap">
              {["زيادة", "خصم", "سعر"].map((o) => (
                <button
                  key={o}
                  className="green"
                  onClick={() => D({ change: x, op: o })}
                >
                  {o}
                </button>
              ))}
              <button onClick={() => D({ edit: x })}>
                <SquarePen />
                تعديل
              </button>
              <button
                onClick={() =>
                  D({
                    edit: {
                      name: x.name,
                      cat: x.cat,
                      sub: x.sub,
                      vehicle: x.vehicle,
                    },
                  })
                }
              >
                <Copy />
                نوع جديد
              </button>
              <button
                onClick={() =>
                  go(1, { q: x.name.split(" ").slice(0, 3).join(" ") })
                }
              >
                الأنواع المشابهة
              </button>
              <button
                onClick={() => {
                  context.current = [x.id];
                  go(2);
                  L("");
                }}
              >
                اسأل المَلِك
              </button>
              <button
                onClick={() =>
                  confirm("تأكيد تغيير الأرشفة؟") && save(x, "أرشفة")
                }
              >
                <Archive />
                {x.archived ? "استرجاع" : "أرشفة"}
              </button>
            </div>
          </>
        )}
      </div>
    );
  }
  function select(k, title, options) {
    return (
      <select
        value={filters[k] || ""}
        onChange={(e) =>
          update({ [k]: e.target.value, ...(k === "cat" ? { sub: "" } : {}) })
        }
      >
        <option value="">{title}</option>
        {options.map((o) => (
          <option key={o}>{o}</option>
        ))}
      </select>
    );
  }
  return (
    <>
      <aside>
        <div className="logo">
          <Crown />
          {info.shop.logo && (
            <img
              style={{ width: 46, height: 46, borderRadius: 12 }}
              src={info.shop.logo}
            />
          )}
          <b>{info.shop.name}</b>
        </div>
        <nav>
          {tabs.map((t, i) => {
            if (
              mobile &&
              (i === 5 || (info.role !== "manager" && ![0, 1, 3].includes(i)))
            )
              return null;
            const Icon = icons[i];
            return (
              <button
                key={i}
                className={tab === i ? "on" : ""}
                onClick={() => go(i)}
              >
                <Icon />
                {t}
              </button>
            );
          })}
        </nav>
        <small className="status">
          ● {info.ai ? "المساعد متصل محليًا" : "وضع البحث المحلي"}
        </small>
      </aside>
      <main className={"view" + tab}>
        {tab !== 2 && info.role === "manager" && (
          <button className="king" onClick={() => go(2)}>
            <Crown /> اسأل المَلِك
          </button>
        )}
        <header className="flex">
          <h1>{tabs[tab]}</h1>
          <small className="net">
            {live ? "● متصل محليًا" : "بنعيد الاتصال…"}
          </small>
          <div className="flex">
            <button title="الوضع الليلي" onClick={() => theme("darkMode")}>
              <SunMoon />
            </button>
            <button title="تكبير" onClick={() => theme("largeMode")}>
              <Type />
            </button>
          </div>
          <button
            hidden={info.role !== "manager"}
            style={info.role !== "manager" ? { display: "none" } : {}}
            className="green"
            onClick={() => D({ edit: { cat: filters.cat, sub: filters.sub } })}
          >
            <Plus />
            إضافة قطعة
          </button>
        </header>
        {inbox && (
          <div className="panel transfer">
            <img src={inbox} />
            <a href={inbox} download="mobile.jpg">
              حفظ صورة الموبايل
            </a>
            <button onClick={() => setInbox("")}>إغلاق</button>
          </div>
        )}
        {mobile && info.role === "manager" && tab === 0 && (
          <label className="panel stack">
            إرسال صورة للكمبيوتر
            <input
              type="file"
              accept="image/*"
              capture="environment"
              onChange={(e) =>
                photo(e.target.files[0], async (pic) => {
                  try {
                    await api("handoff", { photo: pic });
                    notify("وصلت للكمبيوتر");
                  } catch (err) {
                    notify(err.message);
                  }
                })
              }
            />
          </label>
        )}
        {tab === 3 && !mobile && (
          <div className="heading">
            <h2>طلبية المورد</h2>
            <a href="/api/needs" download="needs.xlsx">
              تنزيل النواقص Excel
            </a>
          </div>
        )}
        {tab === 6 && (
          <Order
            api={api}
            notify={notify}
            info={info}
            refresh={refresh}
            initial={order}
          />
        )}
        {tab === 0 && (
          <>
            <div className="hero">
              <div className="heroTop">
                <div>
                  <small>
                    المخزون المحلي · {info.embeddings.toLocaleString("en-US")}{" "}
                    صنف
                  </small>
                  <h2>بتدوّر على إيه النهارده؟</h2>
                </div>
                {info.role === "manager" && (
                  <button
                    className="heroMic"
                    onClick={() => {
                      go(2);
                      unlockAudio();
                      setTimeout(() => {
                        if (currentTab.current === 2) {
                          oneShot.current = true;
                          startListening.current();
                        }
                      }, 180);
                    }}
                  >
                    <Mic />
                    اتكلم مع الملك
                  </button>
                )}
              </div>
              {search}
              <div className="flex wrap tools">
                {!mobile && (
                  <button onClick={() => go(5)}>
                    <ScanBarcode />
                    ربط الموبايل
                  </button>
                )}
                {info.role === "manager" && (
                  <>
                    <button onClick={() => quick()}>
                      <Receipt />
                      تصوير فاتورة
                    </button>
                    <button onClick={() => quick("بيع")}>
                      <ShoppingCart />
                      بيع سريع
                    </button>
                  </>
                )}
                <label className="camera">
                  <Camera />
                  بحث بالشكل
                  <input
                    hidden
                    type="file"
                    accept="image/*"
                    onChange={(e) =>
                      photo(e.target.files[0], async (photo) => {
                        try {
                          const items = await api("visual", { photo });
                          if (items.length) D({ images: items });
                          else notify("ضيف صور للأصناف الأول");
                        } catch {
                          notify("راجع الصورة");
                        }
                      })
                    }
                  />
                </label>
              </div>
            </div>
            {!filters.q && (
              <>
                <div className="heading">
                  <h2>الأقسام</h2>
                  <button className="plain" onClick={() => A(!all)}>
                    {all ? "عرض أقل" : "كل الأقسام"}
                    <ChevronLeft />
                  </button>
                </div>
                <div className="cats">
                  {[...info.cat]
                    .sort(
                      (a, b) =>
                        Number(!!categories[b]) - Number(!!categories[a]) ||
                        info.counts[b] - info.counts[a],
                    )
                    .sort(
                      (a, b) =>
                        (savedOrder.includes(a) ? savedOrder.indexOf(a) : 999) -
                        (savedOrder.includes(b) ? savedOrder.indexOf(b) : 999),
                    )
                    .slice(0, all ? 100 : 8)
                    .map((c, i) => {
                      let Icon = categories[c] || Layers;
                      return (
                        <button
                          key={c}
                          draggable
                          onDragStart={(e) =>
                            e.dataTransfer.setData("text/plain", c)
                          }
                          onDragOver={(e) => e.preventDefault()}
                          onDrop={(e) => {
                            const src = e.dataTransfer.getData("text/plain");
                            if (!info.cat.includes(src)) return;
                            const list = [
                              ...document.querySelectorAll(".cats button"),
                            ]
                              .map((b) => b.dataset.cat)
                              .filter((v) => v !== src);
                            list.splice(i, 0, src);
                            arrange(list);
                            localStorage.categories = JSON.stringify(list);
                          }}
                          data-cat={c}
                          onClick={() => go(1, { cat: c })}
                        >
                          <span className={"tile c" + (i % 4)}>
                            <Icon />
                          </span>
                          <span>
                            {c}
                            <small>{info.counts[c]} سجل</small>
                          </span>
                        </button>
                      );
                    })}
                </div>
              </>
            )}
            <div className="heading">
              <h2>
                {filters.q ? "نتائج البحث" : filters.mode || "قطع الغيار"}
              </h2>
              <div className="flex wrap">
                <button
                  onClick={() => update({ mode: filters.mode ? "" : "مفضلة" })}
                >
                  <Star />
                  المفضلة
                </button>
                <button onClick={() => go(1, filters)}>عرض الكل</button>
              </div>
            </div>
          </>
        )}
        {(tab === 1 || tab === 3) && (
          <>
            <div className="panel stack">
              {search}
              <div className="flex wrap">
                {select("cat", "كل الأقسام", info.cat)}
                {select("sub", "القسم الفرعي", info.subs[filters.cat] || [])}
                {select("origin", "المنشأ", info.origin)}
                {select("brand", "الماركة", info.brand)}
                {select("vehicle", "العربية", info.vehicle)}
                {select("mode", "كل الحالات", [
                  "متاح",
                  "ناقص",
                  "نفد",
                  "مفضلة",
                  "مراجعة",
                  "تصنيف تقديري",
                  "أرشيف",
                ])}
                <input
                  type="number"
                  placeholder="أقصى سعر"
                  value={filters.max || ""}
                  onChange={(e) => update({ max: e.target.value })}
                />
                <button onClick={() => go(tab)}>مسح الفلاتر</button>
              </div>
            </div>
            <div className="heading">
              <h3>{results.count} نتيجة</h3>
              <button onClick={() => group(!compact)}>
                {compact ? "قائمة" : "تجميع الأنواع"}
              </button>
              <button onClick={() => update({ sort: !filters.sort })}>
                {filters.sort ? "حسب التطابق" : "الأرخص أولاً"}
              </button>
            </div>
          </>
        )}
        {[0, 1, 3].includes(tab) && (
          <>
            <div className="panel products">
              {compact
                ? Object.entries(
                    Object.groupBy(results.items, (x) => x.name),
                  ).map(([k, rows]) => (
                    <details key={k}>
                      <summary>
                        {k} • {rows.length} في الصفحة
                      </summary>
                      {rows.map(card)}
                    </details>
                  ))
                : results.items.map(card)}
              {!results.items.length && <p>مفيش قطع مطابقة</p>}
            </div>
            {tab === 0 && recent.length > 0 && (
              <div className="flex wrap">
                <Clock />
                آخر قطع فتحتها{" "}
                {recent.slice(0, 5).map((id) => (
                  <button key={id} onClick={() => go(1, { q: "#" + id })}>
                    #{id}
                  </button>
                ))}
              </div>
            )}
            {tab !== 0 && (
              <div className="flex">
                <button
                  disabled={!filters.offset}
                  onClick={() => {
                    F({ ...filters, offset: filters.offset - 25 });
                    window.scrollTo(0, 0);
                  }}
                >
                  السابق
                </button>
                <button
                  disabled={(filters.offset || 0) + 25 >= results.count}
                  onClick={() => {
                    F({ ...filters, offset: (filters.offset || 0) + 25 });
                    window.scrollTo(0, 0);
                  }}
                >
                  التالي
                </button>
              </div>
            )}
          </>
        )}
        {tab === 2 && (
          <div className="panel chat">
            {mobile && !navigator.mediaDevices?.getUserMedia && (
              <small>
                زر الصوت لرفع تسجيل قصير. أو استخدم ميكروفون الكيبورد.
              </small>
            )}
            <div className="flex chatHead">
              <Crown />
              <b>المَلِك</b>
              <button
                onClick={() => {
                  unlockAudio();
                  localStorage.malekSpeak = speak ? "0" : "1";
                  if (speak) finishVoice();
                  VV(!speak);
                  if (!speak) read("أهلا يا حاج");
                }}
              >
                <Volume2 />
                {speak ? "كتم" : "صوت"}
              </button>
              <small>
                {info.semanticReady ? "بحث بالمعنى" : "بحث بالاسم والكود"} ·{" "}
                {info.embeddings?.toLocaleString("en-US")} سجل
              </small>
              <button
                onClick={() => {
                  context.current = [];
                  approval.current = null;
                  M([]);
                }}
              >
                محادثة جديدة
              </button>
            </div>
            <div
              className={
                "studio " + (recording ? "listen" : talking ? "reply" : "")
              }
            >
              <button
                type="button"
                className="voiceKey"
                title="اتكلم مع الملك"
                disabled={decoding || busy}
                onClick={() => {
                  if (!recording) {
                    oneShot.current = !loop.current;
                    unlockAudio();
                  }
                  voice();
                }}
              >
                {talking ? <Volume2 /> : <Mic />}
              </button>
              <div className="voiceContent" aria-live="polite">
                <b>
                  {talking
                    ? "الملك بيرد عليك"
                    : recording
                      ? "سامعك… اسكت ثانية عشان أرد"
                      : decoding
                        ? "بفهم كلامك…"
                        : busy
                          ? "بجهّز الرد…"
                          : "اتكلم مع الملك"}
                </b>
                {recording || talking ? (
                  <div className="soundLines">
                    {waveform.map((v, i) => (
                      <i
                        key={i}
                        style={{ height: 3 + Math.round(v * 25) + "px" }}
                      />
                    ))}
                  </div>
                ) : (
                  <span>
                    {lastTurn && !busy
                      ? "سمعت «" + lastTurn + "»"
                      : "اسأل عن قطعة أو سعر وأنا هردّ عليك بصوتي"}
                  </span>
                )}
              </div>
              <button
                className="tune"
                onClick={() => {
                  showHelp(!help);
                  if (!help)
                    api("pronunciation", {})
                      .then(lex)
                      .catch(() => {});
                }}
              >
                ضبط الصوت
              </button>
            </div>
            {help && (
              <div className="audioSetup">
                <div className="flex wrap">
                  <button
                    onClick={() =>
                      read(
                        "أهلاً يا حاج، أنا الملك. لو سامعني كويس، الميكروفون جاهز للتجربة.",
                      )
                    }
                  >
                    اختبار السماعة
                  </button>
                  {outputs.length > 0 &&
                    window.AudioContext?.prototype?.setSinkId && (
                      <select
                        aria-label="السماعة"
                        value={output}
                        onChange={(e) => {
                          setOutput(e.target.value);
                          localStorage.malekOutput = e.target.value;
                          sound.current
                            ?.setSinkId(e.target.value)
                            .catch(() => {});
                        }}
                      >
                        <option value="">السماعة الأساسية</option>
                        {outputs.map((d) => (
                          <option key={d.deviceId} value={d.deviceId}>
                            {d.label}
                          </option>
                        ))}
                      </select>
                    )}
                  <label>
                    <input
                      type="checkbox"
                      checked={dictMode}
                      onChange={(e) => modeChange(e.target.checked)}
                    />{" "}
                    إملاء فقط في زر الكتابة
                  </label>
                </div>
                {replyFile && <audio controls src={replyFile} />}
                <form
                  className="words"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const form = e.currentTarget;
                    try {
                      lex(
                        await api(
                          "pronunciation",
                          Object.fromEntries(new FormData(form)),
                        ),
                      );
                      form.reset();
                      notify("اتحفظ التصحيح");
                    } catch (err) {
                      audioProblem(err.message);
                    }
                  }}
                >
                  <input
                    name="heard"
                    placeholder="الاسم اللي سمعته غلط"
                    required
                  />
                  <input
                    name="correct"
                    placeholder="الاسم الصح للقطعة"
                    required
                  />
                  <button>علّم الملك</button>
                </form>
                <small>
                  التصحيح للأسماء فقط. مش بيغيّر الأكواد والكميات.{" "}
                  {latency && "آخر تسجيل اتحوّل في " + latency + " ثانية"}
                </small>
                {Object.entries(lexicon).map(([k, v]) => (
                  <button
                    key={k}
                    onClick={async () =>
                      lex(await api("pronunciation", { heard: k, correct: "" }))
                    }
                  >
                    {k} ← {v} ×
                  </button>
                ))}
              </div>
            )}
            {audioError && (
              <div className="voiceProblem">
                {audioError}
                {replyFile && <audio controls src={replyFile} />}
              </div>
            )}
            <div className="voicebar">
              {navigator.mediaDevices?.getUserMedia && (
                <button
                  className="green"
                  disabled={!hands && (busy || decoding || recording)}
                  onClick={() => {
                    if (hands) {
                      finishVoice();
                      return;
                    }
                    unlockAudio();
                    loop.current = true;
                    handsMode(true);
                    L("");
                    startListening.current();
                  }}
                >
                  {hands ? "إنهاء المحادثة" : "محادثة صوتية"}
                </button>
              )}
              {talking && (
                <button
                  onClick={() => {
                    mute();
                    if (hands) resumeLoop();
                  }}
                >
                  قاطع الملك
                </button>
              )}
              <label>
                سرعة الصوت{" "}
                <select
                  value={rate}
                  onChange={(e) => {
                    localStorage.rate = e.target.value;
                    setRate(Number(e.target.value));
                  }}
                >
                  {[0.85, 1, 1.15, 1.3].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={wake}
                  onChange={(e) => wakeMode(e.target.checked)}
                />{" "}
                نداء «يا ملك»
              </label>
              {hands && (
                <small>
                  {talking
                    ? "الملك بيرد…"
                    : recording
                      ? "الميكروفون مفتوح، اتكلم واسكت ثانية"
                      : decoding
                        ? "بسمع التسجيل…"
                        : "ثانية واحدة…"}
                </small>
              )}
            </div>
            <div className="scroll">
              {!messages.length && (
                <>
                  <h2>اسألني عن أي قطعة</h2>
                  {[
                    "عندي دسك لاف؟",
                    "بكام ISC506؟",
                    "إيه القطع اللي خلصت؟",
                  ].map((t) => (
                    <button key={t} onClick={() => ask(t)}>
                      {t}
                    </button>
                  ))}
                </>
              )}
              {messages.map((m, i) => (
                <div key={i}>
                  <p className="mine">{m.text}</p>
                  {m.answer && (
                    <div className="answer">
                      {m.answer}
                      <button
                        className="replay"
                        onClick={() => {
                          finishVoice();
                          read(m.answer);
                        }}
                      >
                        اسمع الرد
                      </button>
                      <small>{m.ai ? "المَلِك · Qwen 3.5" : "المَلِك"}</small>
                      {m.token && approval.current === m.token && (
                        <div className="flex">
                          <button
                            className="green"
                            disabled={busy}
                            onClick={() => ask("أكد")}
                          >
                            تأكيد
                          </button>
                          <button disabled={busy} onClick={() => ask("إلغاء")}>
                            إلغاء
                          </button>
                        </div>
                      )}
                      {m.items?.map((x) => (
                        <button key={x.id} onClick={() => choose(x, m)}>
                          {name(x)} · {money(x.price)} · الرصيد {x.qty ?? "؟"}{" "}
                          {x.semantic
                            ? "(قريب في المعنى)"
                            : x.similar
                              ? "(مشابه)"
                              : ""}{" "}
                          ‹
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {busy && <p>ثانية واحدة…</p>}
              <div ref={bottom} />
            </div>
            <div className="flex wrap suggestions">
              {!approval.current &&
                messages.length > 0 &&
                context.current.length > 0 &&
                [
                  "قارن بينهم",
                  "أرخص واحد",
                  "نقص منه واحدة",
                  "رجع آخر تعديل",
                ].map((t) => (
                  <button key={t} disabled={busy} onClick={() => ask(t)}>
                    {t}
                  </button>
                ))}
            </div>
            {(recording || previewAudio || mics.length > 0) && (
              <div className="dictation">
                {recording && (
                  <>
                    <b>
                      {level > 3
                        ? "سامعك… اضغط إيقاف لما تخلص"
                        : "قرّب من الميكروفون"}
                    </b>
                    <meter min={0} max={100} value={level} />
                  </>
                )}
                {!recording && mics.length > 0 && (
                  <select
                    aria-label="الميكروفون"
                    value={mic}
                    onChange={(e) => {
                      setMic(e.target.value);
                      localStorage.malekMic = e.target.value;
                    }}
                  >
                    <option value="">ميكروفون الجهاز الأساسي</option>
                    {mics
                      .filter((m) => m.deviceId !== "default")
                      .map((m, i) => (
                        <option key={m.deviceId} value={m.deviceId}>
                          {m.label || "ميكروفون " + (i + 1)}
                        </option>
                      ))}
                  </select>
                )}
                {previewAudio && <audio controls src={previewAudio} />}
                {decoding && <span>بحوّل الصوت لكلام على جهازك…</span>}
                {dictation && (
                  <>
                    <small>راجع الكلام قبل الإرسال · {dictation.model}</small>
                    {line !== dictation.text && (
                      <button onClick={() => L(dictation.text)}>
                        استخدم «{dictation.text}»
                      </button>
                    )}
                    {dictation.text !== dictation.transcript && (
                      <button onClick={() => L(dictation.transcript)}>
                        النص الأصلي «{dictation.transcript}»
                      </button>
                    )}
                  </>
                )}
              </div>
            )}
            <input
              type="file"
              ref={voiceFile}
              hidden
              style={{ display: "none" }}
              accept="audio/*"
              capture="user"
              onChange={(e) => {
                const f = e.target.files[0];
                e.target.value = "";
                decodeSpeech(f);
              }}
            />
            <form
              className="flex"
              onSubmit={(e) => {
                e.preventDefault();
                ask(line);
              }}
            >
              <button
                type="button"
                disabled={decoding || busy}
                title="تسجيل صوتي محلي"
                aria-label="تسجيل صوتي محلي"
                onClick={() => {
                  if (!recording) oneShot.current = !dictMode && !loop.current;
                  voice();
                }}
              >
                <Mic />
                {recording
                  ? "إيقاف"
                  : decoding
                    ? "تحويل…"
                    : dictMode
                      ? "إملاء"
                      : "اتكلم"}
              </button>
              <input
                value={line}
                onChange={(e) => L(e.target.value)}
                placeholder="اتكلم مع الملك أو اسأله عن قطعة…"
              />
              <button
                disabled={busy || recording || decoding}
                className="green"
              >
                <Send />
                إرسال
              </button>
            </form>
          </div>
        )}
        {tab === 4 && (
          <div className="panel stack">
            {!info.history.length && "لسه مفيش تعديلات"}
            {info.history.map((e) => (
              <div className="flex event" key={e.id}>
                <div>
                  <b>
                    {e.device} {e.kind} {e.invoice} {e.op} · {name(e.after)}
                  </b>
                  <small>
                    {e.time} · الرصيد {e.before?.qty ?? "؟"} ←{" "}
                    {e.after.qty ?? "؟"} · {money(e.before?.price)} ←{" "}
                    {money(e.after.price)}
                  </small>
                </div>
                <button onClick={() => undo(e)}>
                  <Undo2 />
                  تراجع
                </button>
              </div>
            ))}
          </div>
        )}
        {tab === 5 && (
          <div className="stack">
            <div className="panel stack">
              <h2>ربط الموبايل</h2>
              {status?.requested && (
                <div className="approval">
                  <h3>طلب ربط من {status.requested.name}</h3>
                  <p>
                    طابق الرقم ده مع شاشة الموبايل قبل الموافقة. الصلاحية{" "}
                    {
                      {
                        viewer: "بحث فقط",
                        seller: "بحث وخصم",
                        manager: "مدير المخزون",
                      }[status.role]
                    }
                  </p>
                  <b className="pairNumber">{status.requested.match}</b>
                  <div className="flex">
                    {[true, false].map((allow) => (
                      <button
                        key={String(allow)}
                        className={allow ? "green" : ""}
                        onClick={async () => {
                          try {
                            setStatus(
                              await api("mobile", {
                                decision: status.requested.id,
                                allow,
                              }),
                            );
                          } catch (e) {
                            notify(e.message);
                          }
                        }}
                      >
                        {allow ? "موافقة" : "رفض"}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="flex wrap">
                <select
                  aria-label="صلاحية الموبايل"
                  value={phoneRole}
                  onChange={(e) => role(e.target.value)}
                >
                  <option value="viewer">بحث فقط</option>
                  <option value="seller">بحث وخصم</option>
                  <option value="manager">مدير المخزون</option>
                </select>
                <label>
                  <input
                    type="checkbox"
                    checked={remember}
                    onChange={(e) => trust(e.target.checked)}
                  />{" "}
                  جهاز موثوق لمدة ٣٠ يوم
                </label>
              </div>
              <p>
                امسح الكود خلال ٣ دقايق على نفس الشبكة. الاتصال بشهادة محلية.
                طابق البصمة قبل الثقة فيها. افتح الربط من الكمبيوتر كل مرة تشغّل
                البرنامج. إيقاف الربط بيلغي الأجهزة المحفوظة.
              </p>
              <button
                className="green"
                disabled={pairing}
                onClick={() => pair()}
              >
                {link ? "إيقاف الربط" : "إظهار كود الربط"}
              </button>
              {!link && status?.active && (
                <button onClick={() => pair(true)}>
                  فصل الأجهزة وإعادة الربط
                </button>
              )}
              {link && (
                <div className="pairbox">
                  {status?.code ? (
                    <div className="qrPanel">
                      <QRCodeSVG
                        className="phonecode"
                        value={link}
                        size={310}
                        marginSize={5}
                        level="Q"
                        title="كود ربط موبايل واحد"
                      />
                      <div>
                        <h3>امسح الكود بالكاميرا</h3>
                        <p>
                          أو افتح العنوان ده في متصفح الموبايل واكتب الكود
                          المؤقت.
                        </p>
                        <strong dir="ltr">{new URL(link).origin}</strong>
                        <b className="pairNumber">{status.code}</b>
                        <small>
                          صالح لمدة {status.ticketSeconds} ثانية · وافق على
                          الطلب من هنا
                        </small>
                      </div>
                    </div>
                  ) : (
                    <b>
                      {status?.requested
                        ? "راجع طلب الجهاز فوق"
                        : status?.connected
                          ? "✓ الموبايل اتربط"
                          : "الكود انتهى أو اتستخدم، اضغط كود لجهاز إضافي"}
                    </b>
                  )}
                  <small>
                    لو غيرت الصلاحية اعمل كود جديد. لو مسحت الكود ومظهرش طلب،
                    جرّب الطريقة اليدوية.
                  </small>
                  {status?.fingerprint && (
                    <details>
                      <summary>بصمة الشهادة</summary>
                      <code
                        style={{
                          overflowWrap: "anywhere",
                          direction: "ltr",
                          display: "block",
                        }}
                      >
                        {status.fingerprint}
                      </code>
                    </details>
                  )}
                  {status?.devices?.map((d) => (
                    <div className="flex wrap" key={d.id}>
                      {d.name} •{" "}
                      {
                        { manager: "مدير", seller: "بيع", viewer: "بحث" }[
                          d.role
                        ]
                      }{" "}
                      {d.trusted ? "• موثوق" : ""}
                      <button
                        onClick={async () =>
                          setStatus(await api("mobile", { revoke: d.id }))
                        }
                      >
                        فصل الجهاز
                      </button>
                    </div>
                  ))}
                  <button disabled={pairing} onClick={() => pair(false, true)}>
                    كود لجهاز إضافي
                  </button>
                  <button disabled={pairing} onClick={() => pair(true)}>
                    كود جديد وإيقاف القديم
                  </button>
                </div>
              )}
            </div>
            <div className="panel stack">
              <h2>بيانات المحل</h2>
              <form
                className="shop"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  const data = Object.fromEntries(f);
                  const save = async (logo) => {
                    try {
                      await api("shop", { ...data, logo });
                      await refresh();
                      notify("اتحفظت بيانات المحل");
                    } catch (err) {
                      notify(err.message);
                    }
                  };
                  if (data.logo?.size) photo(data.logo, save);
                  else save(info.shop.logo);
                }}
              >
                <label>
                  اسم المحل
                  <input name="name" defaultValue={info.shop.name} required />
                </label>
                <label>
                  التليفون
                  <input name="phone" defaultValue={info.shop.phone} />
                </label>
                <label>
                  النشاط
                  <input name="activity" defaultValue={info.shop.activity} />
                </label>
                <label>
                  اللون
                  <input
                    name="color"
                    type="color"
                    defaultValue={info.shop.color}
                  />
                </label>
                <label>
                  اللوجو
                  <input type="file" name="logo" accept="image/*" />
                </label>
                <button className="green">حفظ بيانات المحل</button>
              </form>
              <p>
                الذاكرة {info.ram} جيجا • الرخصة {info.licenseKind} • البحث
                المحلي {info.embeddings} صنف
              </p>
              <div className="flex wrap">
                <a href="/api/excel" download="Malek.xlsx">
                  تصدير Excel
                </a>
                <a href="/api/backup" download="Malek.gz">
                  نسخة احتياطية
                </a>
              </div>
              <label>
                استيراد Excel
                <input
                  type="file"
                  accept=".xlsx"
                  onChange={(e) => upload(e.target.files[0], "import")}
                />
              </label>
              <label>
                استرجاع نسخة
                <input
                  type="file"
                  accept=".gz"
                  onChange={(e) => upload(e.target.files[0], "restore")}
                />
              </label>
            </div>
            {password}
            {info.locked && (
              <button
                onClick={async () => {
                  await api("logout", {});
                  location.reload();
                }}
              >
                قفل البرنامج
              </button>
            )}
          </div>
        )}
      </main>
      {dialog && (
        <div className="overlay" onClick={() => D(null)}>
          <section onClick={(e) => e.stopPropagation()}>
            <button className="close" onClick={() => D(null)}>
              <X />
            </button>
            {modal()}
          </section>
        </div>
      )}
      {notice && (
        <div className="toast">
          {notice}{" "}
          {undoEvent && notice.startsWith("تم " + undoEvent.op + " •") && (
            <button
              style={{ color: "#103337" }}
              onClick={() => undo(undoEvent)}
            >
              تراجع
            </button>
          )}
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("app")).render(<App />);
