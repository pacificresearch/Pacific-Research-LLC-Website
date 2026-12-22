/**
 * Deterministic copywriter. Turns the art direction (mood, subject, domain)
 * into page copy. No numeric claims are invented: "stats" are process markers.
 */
import type { ArtDirection } from "@wsb/schema";
import { Rng } from "./rng.js";
import { deriveSubject, tokenize } from "./direction.js";

export interface Domain {
  key: string;
  words: string[];
  noun: string;          // what they make/deliver
  verb: string;          // what they do
  offerings: Array<[string, string]>; // title, body seed
  phrases: string[];     // kinetic words
  steps: Array<[string, string]>;
}

export const DOMAINS: Domain[] = [
  {
    key: "research",
    words: ["research", "science", "scientific", "lab", "laboratory", "clinical", "health", "medical", "biotech", "data", "analytics", "veteran", "federal", "government"],
    noun: "evidence", verb: "run research programs",
    offerings: [
      ["Research operations", "Protocols, sites and timelines run with the discipline that regulated work demands."],
      ["Data systems", "Clean capture, validation rules and dashboards that keep every record defensible."],
      ["Program management", "One accountable lead from kickoff to closeout, with risks surfaced early."],
      ["Quality & compliance", "Audit-ready documentation, traceable decisions and controls that hold up."],
      ["Field operations", "People and logistics coordinated on the ground, wherever the work happens."],
      ["Technical writing", "Reports, SOPs and briefings written to be read, and acted on."],
    ],
    phrases: ["Evidence", "Rigor", "Clarity", "Accountability", "Signal over noise", "Field-tested", "Audit-ready", "Mission first"],
    steps: [["Scope", "Requirements traced to outcomes before work begins."], ["Staff", "The right specialists matched to each requirement."], ["Run", "Execution with weekly visibility and clear owners."], ["Report", "Results documented, defensible, delivered."]],
  },
  {
    key: "studio",
    words: ["studio", "design", "agency", "brand", "branding", "creative", "art", "portfolio", "photography", "fashion", "film", "architecture", "music", "gallery"],
    noun: "work", verb: "make brands impossible to ignore",
    offerings: [
      ["Brand identity", "Marks, systems and voices built to stay recognisable at every size."],
      ["Art direction", "A point of view held consistently across every frame and surface."],
      ["Motion systems", "Rules for movement, so the brand behaves as well as it looks."],
      ["Web experiences", "Sites engineered for craft and speed in equal measure."],
      ["Campaigns", "Ideas sized for launch day and built to last beyond it."],
      ["Type & image", "Typography and imagery that carry meaning before a word is read."],
    ],
    phrases: ["Craft", "Point of view", "Made by hand", "Form & function", "Light", "Texture", "Rhythm", "Detail"],
    steps: [["Listen", "We start with what makes you unlike anyone else."], ["Shape", "Concepts tested early, refined hard."], ["Build", "Systems made to scale with you."], ["Launch", "Shipped with care, measured honestly."]],
  },
  {
    key: "tech",
    words: ["tech", "software", "saas", "ai", "platform", "app", "startup", "cloud", "developer", "api", "product", "fintech", "crypto", "security", "robotics"],
    noun: "product", verb: "build software that feels inevitable",
    offerings: [
      ["Platform", "A foundation that stays fast and calm as usage grows."],
      ["Integrations", "Connect the tools your team already depends on, without glue code."],
      ["Security", "Sensible defaults, least privilege, and nothing left to chance."],
      ["Analytics", "Answers in seconds, not tickets in a queue."],
      ["Automation", "Repetitive work handled quietly in the background."],
      ["Developer experience", "Docs, SDKs and APIs that respect your time."],
    ],
    phrases: ["Ship faster", "Zero friction", "Built to scale", "Real-time", "Secure by default", "Open", "Composable", "Fast"],
    steps: [["Connect", "Plug in your stack in minutes."], ["Configure", "Shape it to the way your team works."], ["Automate", "Let the routine run itself."], ["Scale", "Grow without re-platforming."]],
  },
  {
    key: "hospitality",
    words: ["restaurant", "cafe", "coffee", "bar", "hotel", "food", "kitchen", "wine", "bakery", "travel", "resort", "spa", "wellness"],
    noun: "experience", verb: "host unforgettable evenings",
    offerings: [
      ["The table", "Seasonal menus built around what is best this week."],
      ["The room", "Light, sound and space tuned for lingering."],
      ["Private events", "Gatherings planned down to the last detail."],
      ["The cellar", "A list chosen with curiosity, poured with care."],
      ["Gifts", "Something of the place to take home."],
      ["Journal", "Notes from the kitchen, the farm and the road."],
    ],
    phrases: ["Seasonal", "Slow", "Gather", "Taste", "Hospitality", "Warmth", "Together", "Tonight"],
    steps: [["Arrive", "A welcome that sets the tone."], ["Settle", "Time slows down."], ["Savour", "Every course a reason to stay."], ["Return", "The kind of place you come back to."]],
  },
];

export const GENERIC_DOMAIN: Domain = {
  key: "generic",
  words: [],
  noun: "work", verb: "make ambitious ideas real",
  offerings: [
    ["Strategy", "Clear priorities, decided early, so effort goes where it counts."],
    ["Design", "Considered form in service of a sharp idea."],
    ["Build", "Engineering that is fast, accessible and robust."],
    ["Launch", "Moments planned so the first impression lands."],
    ["Partnership", "A small senior team that stays close to the work."],
    ["Care", "Ongoing attention after launch, not a hand-off."],
  ],
  phrases: ["Clarity", "Craft", "Momentum", "Precision", "Character", "Ambition", "Focus", "Care"],
  steps: [["Discover", "Understand the problem before solving it."], ["Define", "Turn insight into a sharp direction."], ["Deliver", "Build it properly."], ["Evolve", "Keep improving what works."]],
};

export function detectDomain(direction: string): Domain {
  const tokens = new Set(tokenize(direction));
  let best = GENERIC_DOMAIN;
  let bestScore = 0;
  for (const d of DOMAINS) {
    const s = d.words.reduce((n, w) => n + (tokens.has(w) ? 1 : 0), 0);
    if (s > bestScore) [best, bestScore] = [d, s];
  }
  return best;
}

const cap = (s: string) => (s ? s[0]!.toUpperCase() + s.slice(1) : s);

export interface CopyDeck {
  domain: Domain;
  subject: string;
  hero: { eyebrow: string; title: string; lead: string; primary: string; secondary: string };
  approach: { eyebrow: string; title: string; paras: [string, string]; caption: string; alt: string; cta: string };
  showcase: { eyebrow: string; title: string; intro: string; cards: Array<{ title: string; body: string; tag: string }> };
  rhythm: { eyebrow: string; title: string; phrases: string[]; steps: Array<[string, string]> };
  spotlight: { eyebrow: string; title: string; intro: string; features: Array<[string, string]>; alt: string; cta: string };
  closing: { eyebrow: string; title: string; body: string; cta: string };
  work: {
    hero: { eyebrow: string; title: string; lead: string };
    showcase: { eyebrow: string; title: string; intro: string; cards: Array<{ title: string; body: string; tag: string }> };
  };
  about: {
    hero: { eyebrow: string; title: string; lead: string };
    story: { eyebrow: string; title: string; paras: [string, string]; caption: string; alt: string };
    process: { eyebrow: string; title: string; paras: [string, string]; alt: string };
  };
}

export function writeCopy(art: ArtDirection, seed: string): CopyDeck {
  const rng = new Rng(`${seed}:copy`);
  const domain = detectDomain(art.direction);
  const subject = deriveSubject(art.direction);
  const [m1 = "precise", m2 = "luminous", m3 = "calm"] = art.mood;
  const name = art.name;

  const heroTitles = [
    `${cap(m1)} by design. *${cap(m2)}* by nature.`,
    `Where ${domain.noun} becomes *${m2}*.`,
    `We ${domain.verb} — *${m1}*, end to end.`,
    `${cap(domain.noun)}, made *${m1}*.`,
  ];
  const article = /^(an?|the|our|my|your)\s/i.test(subject) ? "" : /^[aeiou]/i.test(subject) ? "an " : "a ";
  const leadSubject = subject ? `as ${article}${subject}` : `for teams who care about the details`;

  const offerings = rng.sample(domain.offerings, 5);
  const tags = ["Core", "Signature", "Service", "Capability", "Practice"];

  return {
    domain,
    subject,
    hero: {
      eyebrow: `${name} · ${cap(m1)} / ${cap(m2)}`,
      title: rng.pick(heroTitles),
      lead: `${name} brings a ${m1}, ${m3} discipline to ${domain.noun} ${leadSubject} — so what matters is clear, and everything else gets out of the way.`,
      primary: "Start a conversation",
      secondary: "See the work",
    },
    approach: {
      eyebrow: "Approach",
      title: rng.pick([`A *${m2}* way of working.`, `Built on *${m1}* foundations.`, `Considered at every *layer*.`]),
      paras: [
        `Every engagement starts from the same place: a clear brief, an honest plan and one accountable lead. We keep the process ${m3} so the outcome can be ${m2}.`,
        `The result is ${domain.noun} that reads as confidently on a phone at midnight as it does in a boardroom — legible, fast and unmistakably yours.`,
      ],
      caption: `Fig. 01 — ${cap(m2)} form study`,
      alt: `Abstract ${art.graphics.model} rendered in ${m2} light`,
      cta: "How we work",
    },
    showcase: {
      eyebrow: "Capabilities",
      title: `What ${name} *does*.`,
      intro: `A focused set of capabilities, combined to fit the job — never a one-size template.`,
      cards: offerings.map(([title, body], i) => ({ title, body, tag: tags[i % tags.length]! })),
    },
    rhythm: {
      eyebrow: "Principles",
      title: rng.pick([`Kept ${m3}. Built to *move*.`, `The rhythm behind the *work*.`]),
      phrases: rng.sample([...domain.phrases, cap(m1), cap(m2)], 6),
      steps: domain.steps,
    },
    spotlight: {
      eyebrow: "In focus",
      title: rng.pick([`Look *closer*.`, `Every angle, *considered*.`, `Inspect the *detail*.`]),
      intro: `Select a capability to bring it into focus. Drag the form to turn it in the light.`,
      features: rng.sample(domain.offerings, 4).map(([t, b]) => [t, b] as [string, string]),
      alt: `Interactive ${art.graphics.model} that turns as you drag`,
      cta: "Discuss your project",
    },
    work: {
      hero: {
        eyebrow: `${name} · Work`,
        title: rng.pick([`${cap(domain.noun)} in *practice*.`, `What we *deliver*.`, `The work, *up close*.`]),
        lead: `Every capability below is scoped, staffed and run with the same ${m1} discipline, so you know exactly what you are getting and who is accountable for it.`,
      },
      showcase: {
        eyebrow: "Capabilities",
        title: `Everything ${name} *offers*.`,
        intro: `Combine what you need. Each engagement is shaped around the requirement, never a fixed package.`,
        cards: domain.offerings.map(([title, body], i) => ({ title, body, tag: tags[i % tags.length]! })),
      },
    },
    about: {
      hero: {
        eyebrow: `${name} · About`,
        title: rng.pick([`Built on *${m1}* principles.`, `Who we are, *plainly*.`, `A ${m3} team with *${m2}* standards.`]),
        lead: `${name} exists to ${domain.verb}. Here is how we think, how we work, and what you can hold us to.`,
      },
      story: {
        eyebrow: "Our story",
        title: rng.pick([`Small by design. *Serious* by default.`, `Why we *started*.`]),
        paras: [
          `We started ${name} because too much ${domain.noun} arrives late, unclear or unaccountable. We wanted to build the partner we would want to hire: ${m1}, ${m3} and direct.`,
          `That still shapes every decision. Clear scope before work begins, one accountable lead throughout, and honest reporting when something needs to change.`,
        ],
        caption: `Fig. 02 — ${cap(m1)} study`,
        alt: `Abstract ${art.graphics.model} form in ${m1} light`,
      },
      process: {
        eyebrow: "How we work",
        title: rng.pick([`Four steps, *no surprises*.`, `A process you can *see*.`]),
        paras: [
          domain.steps.map(([t, b]) => `${t}: ${b.replace(/\.$/, "")}.`).slice(0, 2).join(" "),
          domain.steps.map(([t, b]) => `${t}: ${b.replace(/\.$/, "")}.`).slice(2).join(" "),
        ],
        alt: `Second view of the ${art.graphics.model} form`,
      },
    },
    closing: {
      eyebrow: "Next step",
      title: rng.pick([`Let’s make something *${m2}*.`, `Ready when *you* are.`, `Start with a *conversation*.`]),
      body: `Tell us what you are working on. You will hear back from a person, not a pipeline.`,
      cta: "Get in touch",
    },
  };
}
