// Optional CPU lab only. No database, application credentials, network or customer inputs.
import { getLlama, LlamaCompletion } from "node-llama-cpp";
import { resolve } from "node:path";
const tasks = [
  [
    "category",
    "Classify the auto part",
    [
      "الفرامل",
      "الفلاتر",
      "التبريد",
      "الإضاءة",
      "الكهرباء",
      "مراجعة لعدم وضوح الصنف",
    ],
    [
      ["تيل قدام للفيرنا", "A"],
      ["فلتر هوا لانوس", "B"],
      ["قربة مية ردياتير", "C"],
      ["كشاف شبورة", "D"],
      ["دينامو استيراد", "E"],
      ["قطعة ٧٨", "F"],
      ["فانوس ورا شمال", "D"],
      ["طقم طنابير", "A"],
      ["ثرموستات مياه", "C"],
      ["Oil filter", "B"],
      ["كتاوت مارش", "E"],
      ["XZ-91", "F"],
    ],
  ],
  [
    "intent",
    "Identify the intent in Egyptian Arabic",
    [
      "سؤال عن سعر",
      "سؤال عن رصيد أو توافر",
      "طلب بيع",
      "طلب مرتجع",
      "استبعاد اختيار",
      "اختيار بديل",
    ],
    [
      ["الاتنين يعملوا كام؟", "A"],
      ["فاضل منه حبتين؟", "B"],
      ["بيعلي تلاتة من دول", "C"],
      ["رجعلي واحدة على الفاتورة", "D"],
      ["بلاش الصيني", "E"],
      ["طب فيه بديل يركب مكانه؟", "F"],
      ["عايز أرجع اللي خدته امبارح", "D"],
      ["متجيبليش اللي خلص", "E"],
      ["نزلها على الزبون بيع", "C"],
      ["عندك منه لسه؟", "B"],
      ["بكام يا معلم", "A"],
      ["غيره يمشي معايا؟", "F"],
    ],
  ],
  [
    "search",
    "Choose the matching catalogue entry. Respect side, vehicle and exclusions. If uncertain choose F",
    [
      "فلتر زيت لانوس L-9",
      "فلتر زيت فيرنا V-9",
      "فانوس خلفي يمين كورولا",
      "فانوس خلفي شمال كورولا",
      "تيل أمامي كوري",
      "لا يوجد تطابق مؤكد",
    ],
    [
      ["فلتر الزيت للفيرنا", "B"],
      ["فانوس كورولا ورا ناحية السواق الشمال", "D"],
      ["فيه تيل كوري قدام؟", "E"],
      ["عندك L-9؟", "A"],
      ["فانوس كورولا خلفي يمين", "C"],
      ["فلتر زيت تويوتا", "F"],
      ["عايز فانوس خلفي كورولا مش الشمال، اليمين", "C"],
      ["فلتر لانوس زيت بكام؟", "A"],
      ["فانوس قدام كورولا", "F"],
      ["V-9", "B"],
      ["تيل أمامي صناعة كوري", "E"],
      ["كورولا خلفي شمال", "D"],
    ],
  ],
];
if (!process.argv[2]) throw Error("Pass a local Qwen GGUF file");
const llama = await getLlama({ gpu: false, build: "never" });
const model = await llama.loadModel({ modelPath: resolve(process.argv[2]) });
const ctx = await model.createContext({ contextSize: 1024, threads: 4 });
const seq = ctx.getSequence();
const completion = new LlamaCompletion({ contextSequence: seq });
const grammar = await llama.createGrammar({ grammar: "root ::= [A-F]" });
for (const [task, instruction, options, examples] of tasks) {
  const choices = options.map((x, i) => "ABCDEF"[i] + ". " + x).join("\n");
  const ms = [];
  let correct = 0;
  const mistakes = [];
  for (const [q, label] of examples) {
    await seq.clearHistory();
    const prompt =
      "<|im_start|>user\n" +
      instruction +
      ". Answer with one letter only.\n" +
      choices +
      "\nInput: " +
      q +
      "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n";
    const input = model.tokenize(prompt, true);
    const start = performance.now();
    const answer = await completion.generateCompletion(input, {
      grammar,
      maxTokens: 1,
      temperature: 0,
    });
    ms.push(Math.round(performance.now() - start));
    if (answer === label) correct++;
    else mistakes.push([q, label, answer]);
  }
  ms.sort((a, b) => a - b);
  console.log(
    JSON.stringify({
      task,
      correct,
      n: ms.length,
      medianMs: (ms[5] + ms[6]) / 2,
      p95Ms: ms[11],
      mistakes,
    }),
  );
}
await ctx.dispose();
await model.dispose();
await llama.dispose();
