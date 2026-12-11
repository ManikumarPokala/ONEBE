/**
 * Sample data for the screen designs. Original and consistent across every screen: one coaching
 * team, invented people, and the sample course "Zone rotations for new squads" on BGMI patch 3.6.
 * Game names are plain descriptive text (GAME_IP_POLICY guardrail 1); diagram labels are generic,
 * never real map or location names (guardrail 3). Shapes follow contracts/ 0.1.1 (types.ts).
 */
import type {
  AssessmentItem,
  Course,
  CourseSummary,
  GamePackSummary,
  GenerationMeta,
  Lesson,
  QaReport,
  Run,
  RunStep,
  StoryboardScene,
  User,
} from "./types";

/** "Now" for every design: relative times are computed from it, so screenshots never drift. */
export const NOW = "2026-12-11T05:00:00Z";

/** A contract-valid id: prefix, then a 26-character ULID (common.schema.json `$defs/id`). */
const id = (prefix: string, n: number) => `${prefix}_01JFQ8ZR4K${String(n).padStart(16, "0")}`;

/* ---- People -------------------------------------------------------------------------------- */

export const people = {
  meera: { id: id("usr", 1), email: "meera.iyer@coaching.example", display_name: "Meera Iyer", roles: ["designer"] },
  ananya: { id: id("usr", 2), email: "ananya.rao@coaching.example", display_name: "Ananya Rao", roles: ["reviewer"] },
  kabir: { id: id("usr", 3), email: "kabir.sethi@coaching.example", display_name: "Kabir Sethi", roles: ["admin"] },
  farah: { id: id("usr", 4), email: "farah.qureshi@coaching.example", display_name: "Farah Qureshi", roles: ["viewer"] },
  rohan: { id: id("usr", 5), email: "rohan.mehta@coaching.example", display_name: "Rohan Mehta", roles: ["designer"] },
  vikram: {
    id: id("usr", 6),
    email: "vikram.bhat@coaching.example",
    display_name: "Vikram Bhat",
    roles: ["admin", "reviewer"],
  },
  sana: { id: id("usr", 7), email: "sana.dsouza@coaching.example", display_name: "Sana D'Souza", roles: ["designer"] },
} satisfies Record<string, User>;

/** The signed-in person in each role variant. */
export const designer: User = people.meera;
export const reviewer: User = people.ananya;
export const admin: User = people.kabir;
export const viewer: User = people.farah;

/* ---- Game packs ---------------------------------------------------------------------------- */

export const gamePacks: GamePackSummary[] = [
  { id: "bgmi", name: "BGMI", patch_version: "3.6", enabled: true },
  { id: "free-fire", name: "Free Fire", patch_version: "OB48", enabled: true },
  { id: "valorant", name: "VALORANT", patch_version: "9.10", enabled: false },
];

export const gameName = (gameId: string) => gamePacks.find((pack) => pack.id === gameId)?.name ?? gameId;

/* ---- The sample course --------------------------------------------------------------------- */

export const COURSE_ID = id("crs", 101);
const RUN_PLAN = id("run", 1);
const RUN_FULL = id("run", 2);
const RUN_REGEN_FAILED = id("run", 3);
const RUN_REGEN = id("run", 4);

const M = [id("mod", 1), id("mod", 2), id("mod", 3), id("mod", 4)] as const;
const L = Array.from({ length: 12 }, (_, index) => id("les", index + 1));
const lesson = (index: number) => L[index] ?? L[0] ?? "";

const meta = (version: number, generated_at: string, run_id = RUN_FULL, edited = false): GenerationMeta => ({
  run_id,
  version,
  generated_at,
  model_id: "google/gemma-4-12B-it-qat-w4a16-ct",
  edited_by_human: edited,
});

export const objectives = [
  { id: "obj-1", text: "Read the zone timer and shrink pattern to decide when to move" },
  { id: "obj-2", text: "Choose a rotation path that keeps cover and avoids third parties" },
  { id: "obj-3", text: "Call a rotation clearly so the whole squad moves together" },
  { id: "obj-4", text: "Hold the zone edge and enter late zones without losing a player" },
];

export const course: Course = {
  id: COURSE_ID,
  input: {
    game: "bgmi",
    topic: "Zone rotations for new squads",
    target_audience: "Squads of four in their first ranked season who survive the early game but lose players at the zone edge",
    skill_level: "intermediate",
    region: "India",
    language: "en",
    learning_objectives: objectives.map((objective) => objective.text),
  },
  plan: {
    duration_minutes: 90,
    module_count: 4,
    lessons_per_module: 3,
    formats: ["text", "video", "slides", "handout", "diagram"],
    assessment_types: ["multiple_choice", "multiple_select", "short_answer"],
    media_plan: { videos_per_lesson: 1, target_video_minutes: 3, slide_deck_per_module: true, handout_per_lesson: true },
    rationale:
      "Intermediate squads already loot and fight well, so the course spends its time on decisions: when to move, which way, and how to call it. Four modules follow a match from the first circle to the last, with three short lessons each so every video stays near three minutes. Rotation paths are easier to see than to read, so each lesson gets a diagram; infographics would repeat them.",
    edited_by_designer: true,
  },
  game_patch_version: "3.6",
  status: "in_review",
  frame: {
    title: "Zone rotations for new squads",
    description:
      "A match is lost at the zone edge more often than in the first fight. This course teaches a squad to read the zone, pick a path that keeps cover, call the move early and arrive in the final circles with all four players.",
    audience: "Squads of four in their first ranked season, playing in India, who survive the early game but lose players at the zone edge.",
    prerequisites: ["Comfortable with the BGMI controls, inventory and map screen", "At least 20 classic squad matches played"],
    objectives,
    outcomes: [
      "Plan the next rotation before the timer starts, not when the zone arrives",
      "Pick between the edge and the centre of the next circle for a stated reason",
      "Make one clear rotation call that names the path, the cover and the timing",
      "Finish more matches in the top ten with the whole squad alive",
    ],
    duration_minutes: 90,
    pathway: [
      { stage: "Read the zone", summary: "How the zone moves, and what it costs to be late.", module_ids: [M[0]] },
      { stage: "Move as a squad", summary: "Early and mid-game rotations that keep cover.", module_ids: [M[1], M[2]] },
      { stage: "Finish", summary: "Edge play and the last calls of a match.", module_ids: [M[3]] },
    ],
  },
  modules: [
    {
      id: M[0],
      order: 1,
      title: "Reading the zone",
      summary: "How the zone shrinks, what each phase costs, and when the first move should start.",
      lessons: [
        { id: lesson(0), order: 1, title: "How the zone shrinks", topics: ["Phase timers", "Shrink pattern", "Damage by phase"], objective_ids: ["obj-1"], estimated_minutes: 6 },
        { id: lesson(1), order: 2, title: "Choosing a rotation path", topics: ["Cover", "Open ground", "Third parties"], objective_ids: ["obj-2"], estimated_minutes: 8 },
        { id: lesson(2), order: 3, title: "Timing the first move", topics: ["Leaving loot", "Early versus late"], objective_ids: ["obj-1", "obj-3"], estimated_minutes: 7 },
      ],
    },
    {
      id: M[1],
      order: 2,
      title: "Early rotations",
      summary: "Leaving a hot drop, using vehicles without giving away position, and picking a side of the circle.",
      lessons: [
        { id: lesson(3), order: 1, title: "Rotating out of a hot drop", topics: ["Disengaging", "Regrouping"], objective_ids: ["obj-2", "obj-3"], estimated_minutes: 8 },
        { id: lesson(4), order: 2, title: "Vehicles without giving away position", topics: ["Sound", "Parking", "Exit timing"], objective_ids: ["obj-2"], estimated_minutes: 7 },
        { id: lesson(5), order: 3, title: "Edge or centre: picking a side", topics: ["Circle odds", "Fallback paths"], objective_ids: ["obj-1", "obj-2"], estimated_minutes: 8 },
      ],
    },
    {
      id: M[2],
      order: 3,
      title: "Mid-game movement",
      summary: "Spotting third parties and crossing open ground as four.",
      lessons: [
        { id: lesson(6), order: 1, title: "Spotting third parties", topics: ["Sound cues", "Fight timing"], objective_ids: ["obj-2"], estimated_minutes: 7 },
        { id: lesson(7), order: 2, title: "Crossing open ground", topics: ["Smoke cover", "Spacing"], objective_ids: ["obj-2", "obj-3"], estimated_minutes: 8 },
        { id: lesson(8), order: 3, title: "Compound to compound", topics: ["Clearing", "Holding angles"], objective_ids: ["obj-3"], estimated_minutes: 7 },
      ],
    },
    {
      id: M[3],
      order: 4,
      title: "Final circles",
      summary: "Holding the zone edge, the last calls, and playing for placement.",
      lessons: [
        { id: lesson(9), order: 1, title: "Holding the zone edge", topics: ["Edge angles", "Late entry"], objective_ids: ["obj-4"], estimated_minutes: 8 },
        { id: lesson(10), order: 2, title: "Calling the last rotations", topics: ["Short calls", "Fallbacks"], objective_ids: ["obj-3", "obj-4"], estimated_minutes: 7 },
        { id: lesson(11), order: 3, title: "Playing for placement", topics: ["Points", "When not to fight"], objective_ids: ["obj-4"], estimated_minutes: 9 },
      ],
    },
  ],
  meta: meta(7, "2026-12-11T03:40:00Z", RUN_REGEN, true),
};

export const LESSON_ID = lesson(1);

/** The course at each status, for the role and status variants of S06 and the course nav. */
export function courseAt(status: Course["status"]): Course {
  if (status === "draft" || status === "planning" || status === "generating") {
    return {
      id: course.id,
      input: course.input,
      game_patch_version: course.game_patch_version,
      status,
      plan: status === "planning" ? undefined : course.plan,
    };
  }
  return { ...course, status };
}

/* ---- Lesson 1.2 ---------------------------------------------------------------------------- */

/** Knowledge-base entries the lesson's claims cite (UI only: the knowledge base lands with E04). */
export const sources = [
  { id: "kb-bgmi-3.6-zone-phases", title: "Zone phases and damage, patch 3.6" },
  { id: "kb-bgmi-3.6-vehicle-audio", title: "Vehicle sound ranges, patch 3.6" },
  { id: "kb-bgmi-coaching-cover", title: "Coaching notes: cover on open ground" },
];

export const lessonDetail: Lesson = {
  id: LESSON_ID,
  course_id: COURSE_ID,
  module_id: M[0],
  title: "Choosing a rotation path",
  objective_ids: ["obj-2"],
  game_patch_version: "3.6",
  estimated_minutes: 8,
  explanation:
    "## Why the edge matters\n\nMost squads lose their first player on the way into a circle, not inside it. The path you choose decides how much open ground you cross and who can see you while you cross it.\n\nA good path does three things: it keeps hard cover within a short sprint, it avoids the line between two squads that are already fighting, and it reaches the new circle before the zone starts moving.\n\n## Read the ground before the timer\n\nOpen the map as soon as the next circle appears. Trace two paths: the direct line, and a path that follows ridges, tree lines or compounds. The second is usually longer and almost always safer.\n\n- Count the gaps longer than a short sprint without cover.\n- Mark where a fight is already happening.\n- Pick the path with fewer gaps, even if it takes longer.",
  examples: [
    {
      title: "The ridge instead of the field",
      body: "Your squad is on the east edge with the next circle to the west across a wide field. The ridge to the south adds a short distance but gives cover the whole way.",
    },
  ],
  tactical_breakdowns: [
    {
      title: "Entering behind a fight",
      situation: "Two squads are fighting in a compound on the direct line into the circle.",
      steps: ["Stop at the last cover before the compound", "Let the fight finish or move away from it", "Enter on the side away from the winners"],
      key_takeaway: "A fight on your line is a reason to wait or go round, never to drive through.",
    },
  ],
  drills: [
    {
      title: "Two-path call",
      instructions: ["When the circle appears, each player names one path", "The caller picks one in under ten seconds"],
      duration_minutes: 10,
      repetitions: 5,
      success_criteria: "The squad moves within ten seconds of the circle appearing, on one named path.",
    },
  ],
  training_routines: [],
  scenarios: [],
  claims: [
    {
      text: "Zone damage rises in each later phase",
      verification: { status: "verified", source_ids: ["kb-bgmi-3.6-zone-phases"] },
    },
    {
      text: "A moving vehicle can be heard by squads well beyond your line of sight",
      verification: { status: "verified", source_ids: ["kb-bgmi-3.6-vehicle-audio"] },
    },
    {
      text: "Squads crossing open ground in a line lose fewer players than squads spread wide",
      verification: { status: "verified", source_ids: ["kb-bgmi-coaching-cover"] },
    },
    {
      text: "Most squads rotate at 2:30 into the second phase",
      verification: { status: "unverified", note: "No knowledge-base entry gives a typical rotation time." },
    },
  ],
  meta: meta(3, "2026-12-11T03:40:00Z", RUN_REGEN, true),
};

/* ---- Assessment items (module 1) ----------------------------------------------------------- */

export const assessmentItems: AssessmentItem[] = [
  {
    id: id("itm", 1),
    course_id: COURSE_ID,
    module_id: M[0],
    lesson_id: LESSON_ID,
    type: "multiple_choice",
    objective_ids: ["obj-2"],
    difficulty: "intermediate",
    stem: "Your squad is on the zone's east edge at 2:00. The next circle pulls west across a wide field, and two squads are fighting in the compound on the direct line. What do you do?",
    options: [
      { id: "a", text: "Drive straight through the compound before the fight ends", correct: false, rationale: "You arrive in the middle of a fight with no cover and both squads can turn on you." },
      { id: "b", text: "Rotate along the southern ridge and enter the circle behind the fight", correct: true, rationale: "The ridge keeps cover the whole way and avoids the fight's line of sight." },
      { id: "c", text: "Wait at the edge until the zone forces you to move", correct: false, rationale: "Moving late means crossing the field while the zone deals more damage." },
      { id: "d", text: "Send two players through the compound and two around it", correct: false, rationale: "Splitting the squad halves your firepower in both places." },
    ],
    explanation: "Pick the path with cover and stay off the line between fighting squads, even when it is longer.",
    meta: meta(2, "2026-12-10T11:20:00Z"),
  },
  {
    id: id("itm", 2),
    course_id: COURSE_ID,
    module_id: M[0],
    lesson_id: lesson(0),
    type: "short_answer",
    objective_ids: ["obj-1"],
    difficulty: "intermediate",
    stem: "Explain why moving early in the second phase costs less than moving late.",
    model_answer: "Early, the zone is still and its damage is low, so the squad can stop for cover and fights. Late, the squad moves under pressure and cannot stop.",
    marking_points: ["Zone damage is lower early", "The squad can choose where to stop", "Late movement leaves no time to avoid fights"],
    meta: meta(1, "2026-12-10T11:20:00Z"),
  },
  {
    id: id("itm", 3),
    course_id: COURSE_ID,
    module_id: M[0],
    lesson_id: LESSON_ID,
    type: "multiple_select",
    objective_ids: ["obj-2"],
    difficulty: "intermediate",
    stem: "Which of these make a rotation path safer? Choose all that apply.",
    options: [
      { id: "a", text: "Hard cover within a short sprint", correct: true, rationale: "Cover lets the squad stop when shot at." },
      { id: "b", text: "The shortest distance to the circle", correct: false, rationale: "Short paths often cross the most open ground." },
      { id: "c", text: "Staying off the line between fighting squads", correct: true, rationale: "Both squads are looking along that line." },
      { id: "d", text: "Arriving before the zone starts moving", correct: true, rationale: "There is time to pick a position." },
    ],
    explanation: "Cover, distance from fights and time are what make a path safe, not its length.",
    meta: meta(1, "2026-12-10T11:20:00Z"),
  },
  {
    id: id("itm", 4),
    course_id: COURSE_ID,
    module_id: M[0],
    lesson_id: lesson(2),
    type: "multiple_choice",
    objective_ids: ["obj-1"],
    difficulty: "beginner",
    stem: "The next circle has just appeared and your squad is still looting. When should the first move start?",
    options: [
      { id: "a", text: "As soon as the path is chosen, before the timer runs down", correct: true, rationale: "Moving early leaves time to stop for cover." },
      { id: "b", text: "When the zone starts moving", correct: false, rationale: "By then, every squad is moving and paths are crowded." },
    ],
    explanation: "The timer is planning time, not looting time.",
    meta: meta(1, "2026-12-10T11:20:00Z"),
  },
];

/* ---- QA report ----------------------------------------------------------------------------- */

const SCENE_2 = id("scn", 2);

export const qaReport: QaReport = {
  id: id("qar", 1),
  course_id: COURSE_ID,
  course_version: 7,
  generated_at: "2026-12-11T03:52:00Z",
  summary: { status: "fail", passed: 38, warnings: 4, failures: 2, unverified_claims: 3 },
  objective_coverage: [
    { objective_id: "obj-1", lesson_ids: [lesson(0), lesson(2)], assessment_item_ids: [id("itm", 2), id("itm", 4)], covered: true },
    { objective_id: "obj-2", lesson_ids: [lesson(1), lesson(3)], assessment_item_ids: [id("itm", 1), id("itm", 3)], covered: true },
    { objective_id: "obj-3", lesson_ids: [lesson(2), lesson(8)], assessment_item_ids: [], covered: false },
    { objective_id: "obj-4", lesson_ids: [lesson(9), lesson(11)], assessment_item_ids: [id("itm", 9)], covered: true },
  ],
  checks: [
    {
      check_id: "claims.unverified",
      category: "unverified_claims",
      status: "fail",
      severity: "high",
      message: "No source for \"Most squads rotate at 2:30 into the second phase\"",
      target: { kind: "lesson", id: LESSON_ID },
    },
    {
      check_id: "coverage.objective_assessed",
      category: "objective_coverage",
      status: "fail",
      severity: "high",
      message: "Objective obj-3 has no assessment item",
      target: { kind: "course", id: COURSE_ID },
    },
    {
      check_id: "claims.unverified",
      category: "unverified_claims",
      status: "warn",
      severity: "medium",
      message: "No source for \"Parking behind a rock hides the vehicle from every angle\"",
      target: { kind: "lesson", id: lesson(4) },
    },
    {
      check_id: "claims.unverified",
      category: "unverified_claims",
      status: "warn",
      severity: "medium",
      message: "No source for \"Third parties arrive within 40 seconds of the first shot\"",
      target: { kind: "lesson", id: lesson(6) },
    },
    {
      check_id: "captions.line_length",
      category: "accessibility",
      status: "warn",
      severity: "low",
      message: "A caption line is longer than 42 characters",
      target: { kind: "scene", id: SCENE_2 },
      measured: 47,
    },
    {
      check_id: "content.duration",
      category: "content",
      status: "warn",
      severity: "low",
      message: "Lesson 3.3 runs 4 minutes over its estimate",
      target: { kind: "lesson", id: lesson(8) },
      measured: 11,
    },
  ],
  review: { status: "pending" },
};

export const qaReportPassed: QaReport = {
  ...qaReport,
  summary: { status: "pass", passed: 44, warnings: 0, failures: 0, unverified_claims: 0 },
  objective_coverage: qaReport.objective_coverage.map((row) => ({ ...row, covered: true })),
  checks: [],
};

/* ---- Runs ---------------------------------------------------------------------------------- */

const AGENTS = [
  "orchestrator",
  "research",
  "instructional_design",
  "curriculum",
  "content",
  "assessment",
  "media_production",
  "qa",
  "refinement",
] as const;

/** A full run's nine steps: `done` succeeded, then the given status, then pending. */
function fullSteps(done: number, next?: RunStep["status"], error?: string): RunStep[] {
  return AGENTS.map((agent, index) => ({
    key: agent,
    agent,
    status: index < done ? "succeeded" : index === done && next ? next : "pending",
    attempts: index < done ? 1 : index === done && next ? (next === "failed" ? 3 : 1) : 0,
    ...(index === done && error ? { error } : {}),
  }));
}

/** Seconds per step (UI only: `Run.steps[]` has no timing yet; see SCREENS.md, open questions). */
export const stepSeconds: Record<string, number> = {
  orchestrator: 4,
  research: 130,
  instructional_design: 62,
  curriculum: 105,
  content: 419,
  assessment: 288,
  media_production: 0,
  qa: 74,
  refinement: 51,
};

export const runRunning: Run = {
  id: RUN_FULL,
  course_id: COURSE_ID,
  kind: "full",
  status: "running",
  created_at: "2026-12-11T04:48:00Z",
  steps: fullSteps(4, "running"),
  telemetry: { tokens_in: 48210, tokens_out: 31480, gpu_seconds: 412, render_seconds: 0, wall_seconds: 720, estimated_cost_usd: 0.21 },
};

export const runFullDone: Run = {
  ...runRunning,
  status: "succeeded",
  created_at: "2026-12-10T09:05:00Z",
  steps: fullSteps(9),
  telemetry: { tokens_in: 142600, tokens_out: 96350, gpu_seconds: 1310, render_seconds: 0, wall_seconds: 2280, estimated_cost_usd: 0.41 },
};

export const runFailed: Run = {
  ...runRunning,
  status: "failed",
  steps: fullSteps(
    5,
    "failed",
    "Three assessment items for module 2 did not match the assessment format after three attempts. The lessons written so far are kept.",
  ),
  telemetry: { tokens_in: 88400, tokens_out: 61020, gpu_seconds: 760, render_seconds: 0, wall_seconds: 1420, estimated_cost_usd: 0.26 },
};

export const runCancelled: Run = { ...runRunning, status: "cancelled", steps: fullSteps(3, "skipped") };

export const runPlanDone: Run = {
  id: RUN_PLAN,
  course_id: COURSE_ID,
  kind: "plan",
  status: "succeeded",
  created_at: "2026-12-09T10:12:00Z",
  steps: [
    { key: "orchestrator", agent: "orchestrator", status: "succeeded", attempts: 1 },
    { key: "research", agent: "research", status: "succeeded", attempts: 1 },
    { key: "instructional_design", agent: "instructional_design", status: "succeeded", attempts: 1 },
  ],
  telemetry: { tokens_in: 9800, tokens_out: 2400, gpu_seconds: 58, render_seconds: 0, wall_seconds: 130, estimated_cost_usd: 0.02 },
};

/** The course's history, newest first (`listRuns`). Total cost $0.50. */
export const runHistory: Run[] = [
  {
    id: RUN_REGEN,
    course_id: COURSE_ID,
    kind: "regeneration",
    status: "succeeded",
    created_at: "2026-12-11T03:37:00Z",
    steps: [
      { key: "content", agent: "content", status: "succeeded", attempts: 1 },
      { key: "qa", agent: "qa", status: "succeeded", attempts: 1 },
    ],
    telemetry: { tokens_in: 6100, tokens_out: 3900, gpu_seconds: 48, render_seconds: 0, wall_seconds: 190, estimated_cost_usd: 0.04 },
  },
  {
    id: RUN_REGEN_FAILED,
    course_id: COURSE_ID,
    kind: "regeneration",
    status: "failed",
    created_at: "2026-12-10T12:44:00Z",
    steps: [
      { key: "content", agent: "content", status: "failed", attempts: 3, error: "The lesson text did not match the lesson format after three attempts." },
      { key: "qa", agent: "qa", status: "pending", attempts: 0 },
    ],
    telemetry: { tokens_in: 5200, tokens_out: 3100, gpu_seconds: 40, render_seconds: 0, wall_seconds: 240, estimated_cost_usd: 0.03 },
  },
  runFullDone,
  runPlanDone,
];

/* ---- Storyboard: lesson 1.2's video -------------------------------------------------------- */

const sceneMeta = meta(1, "2026-12-10T10:02:00Z");

export const scenes: StoryboardScene[] = [
  {
    id: id("scn", 1),
    lesson_id: LESSON_ID,
    order: 1,
    purpose: "Open the lesson",
    template_version: "1.0.0",
    target_seconds: 8,
    narration: { segments: [{ id: "s1", text: "Choosing a rotation path. Where you cross decides who sees you crossing." }] },
    visual: { kind: "title_card", title: "Choosing a rotation path", subtitle: "Zone rotations for new squads · Module 1" },
    beats: [],
    meta: sceneMeta,
  },
  {
    id: SCENE_2,
    lesson_id: LESSON_ID,
    order: 2,
    purpose: "Three things a good path does",
    template_version: "1.0.0",
    target_seconds: 30,
    narration: {
      segments: [
        { id: "s1", text: "A good path does three things." },
        { id: "s2", text: "It keeps hard cover within a short sprint, it stays off the line between fighting squads, and it arrives before the zone moves." },
      ],
    },
    visual: {
      kind: "bullet_points",
      heading: "A good path",
      items: [
        { id: "p1", text: "Cover within a short sprint" },
        { id: "p2", text: "Off the line between fights" },
        { id: "p3", text: "In the circle before it moves" },
      ],
    },
    beats: [],
    meta: sceneMeta,
  },
  {
    id: id("scn", 3),
    lesson_id: LESSON_ID,
    order: 3,
    purpose: "Show the ridge path against the direct line",
    template_version: "1.0.0",
    target_seconds: 45,
    narration: {
      segments: [
        { id: "s1", text: "Here is the squad on the east edge. The next circle is across the field to the west.", pause_after_ms: 400 },
        { id: "s2", text: "The direct line runs through the compound, where two squads are already fighting." },
        { id: "s3", text: "The ridge to the south is longer, but it keeps cover the whole way and brings you in behind the fight." },
      ],
    },
    visual: {
      kind: "tactical_map",
      title: "Ridge path against the direct line",
      zones: [
        { id: "circle", label: "Next circle", style: "safe", polygon: [[0.05, 0.12], [0.36, 0.08], [0.42, 0.5], [0.3, 0.86], [0.06, 0.8]] },
        { id: "compound", style: "building", polygon: [[0.5, 0.3], [0.62, 0.3], [0.62, 0.48], [0.5, 0.48]] },
        { id: "fight", style: "danger", polygon: [[0.46, 0.22], [0.66, 0.22], [0.7, 0.56], [0.46, 0.58]] },
        { id: "ridge", label: "Ridge", style: "cover", polygon: [[0.38, 0.78], [0.86, 0.7], [0.88, 0.78], [0.4, 0.88]] },
      ],
      markers: [
        { id: "squad", at: [0.9, 0.42], role: "ally", label: "Your squad" },
        { id: "enemy_a", at: [0.53, 0.36], role: "enemy" },
        { id: "enemy_b", at: [0.58, 0.32], role: "enemy", label: "Fight in the compound" },
        { id: "target", at: [0.24, 0.5], role: "objective" },
      ],
      paths: [
        { id: "direct", style: "line_of_sight", points: [[0.9, 0.42], [0.44, 0.477], [0.36, 0.487], [0.25, 0.5]], label: "Direct line" },
        { id: "ridge_path", style: "rotation", points: [[0.9, 0.42], [0.86, 0.64], [0.62, 0.7], [0.4, 0.72], [0.27, 0.54]], label: "Ridge path" },
      ],
    },
    beats: [],
    meta: sceneMeta,
  },
  {
    id: id("scn", 4),
    lesson_id: LESSON_ID,
    order: 4,
    purpose: "Compare the two paths",
    template_version: "1.0.0",
    target_seconds: 35,
    narration: { segments: [{ id: "s1", text: "Compare the two. The direct line is short and exposed. The ridge is long and covered." }] },
    visual: {
      kind: "comparison",
      title: "Direct line or ridge",
      left: { id: "direct", heading: "Direct line", tone: "dont", points: ["Short", "Open field", "Through the fight"] },
      right: { id: "ridge", heading: "Ridge path", tone: "do", points: ["Longer", "Cover all the way", "Behind the fight"] },
    },
    beats: [],
    meta: sceneMeta,
  },
  {
    id: id("scn", 5),
    lesson_id: LESSON_ID,
    order: 5,
    purpose: "Close with the rule",
    template_version: "1.0.0",
    target_seconds: 20,
    narration: { segments: [{ id: "s1", text: "Take the path with fewer gaps, even when it is longer." }] },
    visual: { kind: "callout", text: "Fewer gaps beat a shorter path.", tone: "key_point" },
    beats: [],
    meta: sceneMeta,
  },
];

/** Narration length per scene in seconds (UI only: from the narration audio, Phase 5). */
export const narrationSeconds: Record<string, number> = {
  [id("scn", 1)]: 7,
  [SCENE_2]: 28,
  [id("scn", 3)]: 42,
  [id("scn", 4)]: 31,
  [id("scn", 5)]: 12,
};

/* ---- Courses list (S02, S19) --------------------------------------------------------------- */

/**
 * `game_patch_version` is not in `CourseSummary` 0.1.1. The designs show it, because the patch
 * appears wherever game content is shown; SCREENS.md lists it as a needed contract addition.
 */
export type CourseListItem = CourseSummary & { game_patch_version?: string };

export const courseList: CourseListItem[] = [
  { id: COURSE_ID, title: "Zone rotations for new squads", topic: "Zone rotations for new squads", game: "bgmi", game_patch_version: "3.6", status: "changes_requested", updated_at: "2026-12-11T03:00:00Z" },
  { id: id("crs", 102), title: "Clutch decisions in the final circle", topic: "Final circle decision making", game: "bgmi", game_patch_version: "3.6", status: "generating", updated_at: "2026-12-11T04:48:00Z" },
  { id: id("crs", 103), title: null, topic: "Vehicle rotations on large maps", game: "bgmi", game_patch_version: "3.6", status: "draft", updated_at: "2026-12-10T15:30:00Z" },
  { id: id("crs", 104), title: "Clash Squad economy basics", topic: "Clash Squad economy", game: "free-fire", game_patch_version: "OB48", status: "approved", updated_at: "2026-12-10T06:10:00Z" },
  { id: id("crs", 105), title: "Gloo wall timing for rushers", topic: "Gloo wall timing", game: "free-fire", game_patch_version: "OB48", status: "in_review", updated_at: "2026-12-08T09:00:00Z" },
  { id: id("crs", 106), title: "Callouts and comms for new IGLs", topic: "In-game leader communication", game: "bgmi", game_patch_version: "3.5", status: "exported", updated_at: "2026-12-05T11:45:00Z" },
  { id: id("crs", 107), title: "Third-party awareness in mid zones", topic: "Third-party awareness", game: "bgmi", game_patch_version: "3.6", status: "failed", updated_at: "2026-12-09T13:20:00Z" },
  { id: id("crs", 108), title: "Rush or hold: reading the enemy squad", topic: "Rush timing", game: "free-fire", game_patch_version: "OB48", status: "in_review", updated_at: "2026-12-07T08:30:00Z" },
];

/** Who made each course (UI only: the creator fields arrive with gap G5). */
export const courseDesigners: Record<string, string> = {
  [COURSE_ID]: "Meera Iyer",
  [id("crs", 102)]: "Meera Iyer",
  [id("crs", 103)]: "Meera Iyer",
  [id("crs", 104)]: "Rohan Mehta",
  [id("crs", 105)]: "Sana D'Souza",
  [id("crs", 106)]: "Rohan Mehta",
  [id("crs", 107)]: "Meera Iyer",
  [id("crs", 108)]: "Rohan Mehta",
};

/** The reviewer's queue (S19), with the review round (UI only, G5). */
export const reviewQueue = [
  { course: courseList[4], designer: "Sana D'Souza", waitingSince: "2026-12-08T09:00:00Z", round: 1 },
  { course: courseList[7], designer: "Rohan Mehta", waitingSince: "2026-12-07T08:30:00Z", round: 2 },
  { course: { ...courseList[0], status: "in_review" }, designer: "Meera Iyer", waitingSince: "2026-12-11T03:52:00Z", round: 2 },
].filter((row): row is { course: CourseListItem; designer: string; waitingSince: string; round: number } => row.course !== undefined);

/* ---- Settings (S16-S18; the management APIs are planned for Phase 3) ------------------------- */

export interface TeamMember {
  user: User;
  status: "active" | "invited";
  last_active?: string;
}

export const team: TeamMember[] = [
  { user: people.kabir, status: "active", last_active: "2026-12-11T04:55:00Z" },
  { user: people.vikram, status: "active", last_active: "2026-12-10T17:20:00Z" },
  { user: people.meera, status: "active", last_active: "2026-12-11T04:50:00Z" },
  { user: people.rohan, status: "active", last_active: "2026-12-10T12:05:00Z" },
  { user: people.sana, status: "active", last_active: "2026-12-09T09:40:00Z" },
  { user: people.ananya, status: "active", last_active: "2026-12-11T03:58:00Z" },
  { user: people.farah, status: "active", last_active: "2026-12-06T14:10:00Z" },
  {
    user: { id: id("usr", 8), email: "nikhil.joshi@coaching.example", display_name: "Nikhil Joshi", roles: ["reviewer"] },
    status: "invited",
  },
];

export interface AuditEvent {
  id: string;
  at: string;
  actor: string;
  action: string;
  target: string;
}

export const auditLog: AuditEvent[] = [
  { id: "a1", at: "2026-12-11T03:58:00Z", actor: "Ananya Rao", action: "Requested changes", target: "Zone rotations for new squads" },
  { id: "a2", at: "2026-12-10T17:22:00Z", actor: "Kabir Sethi", action: "Invited a user", target: "nikhil.joshi@coaching.example (Domain Reviewer)" },
  { id: "a3", at: "2026-12-10T06:10:00Z", actor: "Vikram Bhat", action: "Approved a course", target: "Clash Squad economy basics" },
  { id: "a4", at: "2026-12-09T11:30:00Z", actor: "Kabir Sethi", action: "Enabled a game pack", target: "Free Fire, patch OB48" },
  { id: "a5", at: "2026-12-05T11:40:00Z", actor: "Rohan Mehta", action: "Exported a course", target: "Callouts and comms for new IGLs" },
];

export const coursesPerPack: Record<string, number> = { bgmi: 5, "free-fire": 3, valorant: 0 };

/** Month-to-date cost by course (S18). Budget from ADR 0009. */
export const monthlyCost = {
  month: "December 2026",
  budget_usd: 250,
  rows: [
    { course: "Zone rotations for new squads", runs: 4, gpu_seconds: 1456, cost: 0.5 },
    { course: "Clutch decisions in the final circle", runs: 2, gpu_seconds: 470, cost: 0.23 },
    { course: "Clash Squad economy basics", runs: 5, gpu_seconds: 1720, cost: 0.62 },
    { course: "Gloo wall timing for rushers", runs: 3, gpu_seconds: 1390, cost: 0.47 },
    { course: "Rush or hold: reading the enemy squad", runs: 4, gpu_seconds: 1512, cost: 0.55 },
    { course: "Third-party awareness in mid zones", runs: 2, gpu_seconds: 690, cost: 0.29 },
  ],
  /** Shared services this month (Cloud Run, storage, database), from the billing export. */
  platform_usd: 5.74,
};

export const models = [
  {
    role: "Writing lessons, assessments and scripts",
    name: "Gemma 4 12B instruct (4-bit)",
    model_id: "google/gemma-4-12B-it-qat-w4a16-ct",
    licence: "Apache-2.0",
  },
  { role: "Narration", name: "Kokoro 82M", model_id: "hexgrad/Kokoro-82M", licence: "Apache-2.0" },
];

/* ---- Assets (S11; the asset listing is planned for Phase 5, gap G11) ------------------------ */

export type AssetKind = "video" | "slides" | "handout" | "diagram" | "subtitles";

/** One generated file as the asset library lists it (UI only until the Phase 5 listing exists). */
export interface AssetRow {
  id: string;
  kind: AssetKind;
  name: string;
  course_id: string;
  course_title: string;
  /** Where the asset is used, with the link to that place. */
  used_in: { label: string; to: string };
  format: string;
  updated_at: string;
}

const ZONE = "Zone rotations for new squads";
const CLASH = "Clash Squad economy basics";
const CLASH_ID = id("crs", 104);
const zoneLesson = (index: number) => `/courses/${COURSE_ID}/lessons/${lesson(index)}`;

export const assets: AssetRow[] = [
  { id: id("ast", 1), kind: "video", name: "1.2 Choosing a rotation path", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Lesson 1.2", to: `${zoneLesson(1)}/video` }, format: "MP4 · 2 min 52 s", updated_at: "2026-12-10T10:20:00Z" },
  { id: id("ast", 2), kind: "subtitles", name: "1.2 Choosing a rotation path, English", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Lesson 1.2 video", to: `${zoneLesson(1)}/video` }, format: "VTT · 38 cues", updated_at: "2026-12-10T10:20:00Z" },
  { id: id("ast", 3), kind: "diagram", name: "Ridge path against the direct line", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Lesson 1.2, scene 3", to: `${zoneLesson(1)}/video` }, format: "SVG and PNG", updated_at: "2026-12-10T10:04:00Z" },
  { id: id("ast", 4), kind: "slides", name: "Module 1 deck: Reading the zone", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Module 1", to: `/courses/${COURSE_ID}/curriculum` }, format: "PPTX and PDF · 14 slides", updated_at: "2026-12-10T10:31:00Z" },
  { id: id("ast", 5), kind: "handout", name: "1.2 Choosing a rotation path, handout", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Lesson 1.2", to: zoneLesson(1) }, format: "PDF · 2 pages", updated_at: "2026-12-10T10:33:00Z" },
  { id: id("ast", 6), kind: "diagram", name: "Phase timer chart", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Lesson 1.1, scene 2", to: `${zoneLesson(0)}/video` }, format: "SVG and PNG", updated_at: "2026-12-10T09:58:00Z" },
  { id: id("ast", 7), kind: "slides", name: "Module 2 deck: Early rotations", course_id: COURSE_ID, course_title: ZONE, used_in: { label: "Module 2", to: `/courses/${COURSE_ID}/curriculum` }, format: "PPTX and PDF · 12 slides", updated_at: "2026-12-10T10:36:00Z" },
  { id: id("ast", 8), kind: "video", name: "1.1 Buying for the second round", course_id: CLASH_ID, course_title: CLASH, used_in: { label: "Lesson 1.1", to: `/courses/${CLASH_ID}` }, format: "MP4 · 3 min 05 s", updated_at: "2026-12-09T15:12:00Z" },
  { id: id("ast", 9), kind: "slides", name: "Module 1 deck: Round economy", course_id: CLASH_ID, course_title: CLASH, used_in: { label: "Module 1", to: `/courses/${CLASH_ID}` }, format: "PPTX and PDF · 11 slides", updated_at: "2026-12-09T15:20:00Z" },
];
