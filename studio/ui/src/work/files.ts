// What each file of a version is for: who writes it, who reads it, and the step that shows it. The pipeline's own
// code is the authority (studio/cli.py, plan.py, stills.py, timeline.py, voicecheck.py, score.py, journal.py); this is
// its map for people, shown on the Files page and in each step's "made from" strip.

export type StepId = 'story' | 'cast' | 'frames' | 'clips' | 'sound' | 'screening';

export const STEP_NUMBER: Record<StepId, string> = { story: '01', cast: '02', frames: '03', clips: '04', sound: '05', screening: '06' };
export const STEP_NAME: Record<StepId, string> = {
  story: 'Story', cast: 'Cast & Look', frames: 'Key frames', clips: 'Clips', sound: 'Sound', screening: 'Watch',
};

export type Role = 'source' | 'copy' | 'made' | 'ledger' | 'notes' | 'site' | 'other';

export const ROLES: { id: Role; title: string; hint: string }[] = [
  { id: 'source', title: 'Written by hand: the source', hint: 'Every step reads these. Change the film here.' },
  { id: 'copy', title: 'Copies to read', hint: 'Written out from film.py for people and tools; no step reads them back.' },
  { id: 'made', title: 'Made by a step, read by the next', hint: 'The pipeline passes these along.' },
  { id: 'ledger', title: 'The ledger', hint: 'Every request sent to a model, what it returned, what it cost.' },
  { id: 'notes', title: 'Notes', hint: 'Written when the version was made, for people. Some keep the exact prompts sent.' },
  { id: 'site', title: "The site's notes", hint: 'What was noted and asked for here.' },
  { id: 'other', title: 'Other', hint: '' },
];

export interface FileRole {
  role: Role;
  what: string;
  made: string; // who writes it
  read: string; // who reads it
  steps: StepId[]; // the steps that show it
}

const CATALOGUE: [RegExp, FileRole][] = [
  [/^film\/film\.py$/, {
    role: 'source', steps: ['story', 'cast', 'frames', 'clips', 'sound'],
    what: 'The film itself. The poem (POEM) and how each line is read (DELIVERY); every shot (SHOTS): its picture text, '
      + 'motion text, camera, line, grade and sound; the music cues (CUES); Li Bai’s look (LIBAI); the credits; and the '
      + 'default model for each kind of request (PRODUCTION).',
    made: 'by hand', read: 'every step',
  }],
  [/^production\.json$/, {
    role: 'source', steps: ['cast', 'frames', 'clips', 'sound'],
    what: 'The maker’s choices on top of film.py’s PRODUCTION: which model makes each request, budgets and prices, and '
      + 'what the site asked for (new prompts, deliveries, cast tags, music levels, grades).',
    made: 'by hand, and the site’s runner', read: 'every step (to choose each request’s model); the timeline (levels, grade)',
  }],
  [/^film\/screenplay\.md$/, {
    role: 'copy', steps: ['story'],
    what: 'The film as a screenplay: acts, shots, lines, picture and motion text, camera, sound, the cue table.',
    made: 'python -m studio.cli export, from film.py', read: 'people (01 Story › Screenplay)',
  }],
  [/^film\/shots\.json$/, {
    role: 'copy', steps: ['story', 'frames', 'clips'],
    what: 'The shot list as data: each shot’s time and line, its picture prompt as written (still_prompt, before the look '
      + 'is added) and its clip prompt (video_prompt). The site shows these as the prompts “as written”.',
    made: 'python -m studio.cli export, from film.py', read: 'the site only',
  }],
  [/^film\/subtitles\.srt$/, {
    role: 'copy', steps: ['sound'],
    what: 'The subtitles and title cards, timed.',
    made: 'python -m studio.cli export, from the timeline', read: 'nobody: a deliverable',
  }],
  [/^timeline\.json$/, {
    role: 'made', steps: ['clips', 'sound', 'screening'],
    what: 'The cut. Each shot’s start and length (a shot runs at least as long as its line takes to say), transitions, '
      + 'subtitles and titles, and when each voice part, effect, ambience and music cue plays.',
    made: 'studio.timeline, from film.py, voice/voice.json and production.json',
    read: 'clips (each clip’s length), the score (each cue’s span), face acting, the mix, the edit',
  }],
  [/^voice\/voice\.json$/, {
    role: 'made', steps: ['sound'],
    what: 'For each line, the take in use, split into the poem’s parts with each part’s length; and the check of every '
      + 'take (what speech recognition heard, syllable by syllable).',
    made: 'studio.voicecheck', read: 'the timeline (lengths), the mix',
  }],
  [/^voice\/choices\.json$/, {
    role: 'made', steps: ['sound'], what: 'Voice takes picked by hand; they win over the automatic check.',
    made: 'the site (Use this take)', read: 'studio.voicecheck',
  }],
  [/^score\/score\.json$/, {
    role: 'made', steps: ['sound'], what: 'Each cue’s takes, ranked by how well they fit its prompt and mood.',
    made: 'studio.score pick', read: 'the site (the mix plays the chosen take, score/<cue>.wav)',
  }],
  [/^score\/choices\.json$/, {
    role: 'made', steps: ['sound'], what: 'Music takes picked by hand.', made: 'the site (Use this take)', read: 'studio.score',
  }],
  [/^stills\/prompts\.json$/, {
    role: 'made', steps: ['frames'],
    what: 'The whole prompt of each key frame made on the studio’s machine: the look’s lead, the picture text, the grade, the tail.',
    made: 'studio.stills encode', read: 'the journal (it refuses a frame made from an older prompt); the site',
  }],
  [/^stills\/accepted\.json$/, {
    role: 'made', steps: ['frames'], what: 'Key frames retouched after they were made, and which file replaced which.',
    made: 'studio.stills accept', read: 'studio.stills, the plan, the journal',
  }],
  [/^mix\/mix\.json$/, {
    role: 'made', steps: ['screening'], what: 'The mix’s loudness report.', made: 'studio.mix', read: 'nobody: a check',
  }],
  [/^journal\/attempts\.json$/, {
    role: 'ledger', steps: ['cast', 'frames', 'clips', 'sound'],
    what: 'Every request sent to a model: its route, the exact prompt, the reference pictures, the settings, its state.',
    made: 'studio.produce, as each request is sent', read: 'studio.produce (status, resume); the site (the prompt sent)',
  }],
  [/^journal\/accepted\.json$/, {
    role: 'ledger', steps: ['frames', 'clips', 'sound'],
    what: 'Which result each request put in the film (key frame, clip, voice, music), and from which attempt.',
    made: 'studio.produce (adopt, install)', read: 'studio.produce',
  }],
  [/^journal\/spend\.json$/, {
    role: 'ledger', steps: [], what: 'Every charge: what it was for, its amount, whether the price is an estimate.',
    made: 'studio.produce', read: 'the budget check; Queue › Budget',
  }],
  [/^notes\/CHANGES\.md$/, {
    role: 'notes', steps: [], what: 'What this version changed, and why.',
    made: 'by hand; the runner adds a line per run', read: 'people',
  }],
  [/^notes\/prompts\.json$/, {
    role: 'notes', steps: ['frames'],
    what: 'The exact prompt, model, cost and reference pictures of each key frame bought for this version: a copy of what '
      + 'the journal sent.',
    made: 'the comparison and review scripts', read: 'the site (03 Key frames: “sent”)',
  }],
  [/^notes\/clip_prompts\.json$/, {
    role: 'notes', steps: ['clips'],
    what: 'The exact prompt, model, seconds, settings and start frame of each clip bought: a copy of the journal’s video requests.',
    made: 'the comparison scripts', read: 'the site (04 Clips: “sent”)',
  }],
  [/^notes\/takes\.json$/, {
    role: 'notes', steps: ['frames'], what: 'Key frames set aside: earlier takes kept with their prompts.',
    made: 'the review scripts', read: 'the site (Use another take)',
  }],
  [/^notes\/prompt_patch\.json$/, {
    role: 'notes', steps: [], what: 'Wording added to the prompts for one model in the retake rounds.',
    made: 'the review scripts', read: 'people',
  }],
  [/^notes\/credits\.json$/, {
    role: 'notes', steps: [], what: 'The credits added to the delivered films.', made: 'the delivery script', read: 'people',
  }],
  [/^notes\/speaking_shots\.json$/, {
    role: 'notes', steps: [], what: 'Measurements of the face acting in the speaking shots.', made: 'the face-acting script', read: 'people',
  }],
  [/^notes\//, { role: 'notes', steps: [], what: 'A note kept with the version.', made: 'by hand or a script', read: 'people' }],
  [/^site\/edits\.json$/, {
    role: 'site', steps: [],
    what: 'What was noted on this site: verdicts, notes, marks on frames, takes picked, new prompts, retake requests.',
    made: 'the site (Sync)', read: 'the site; the runner (python -m studio.webapp apply)',
  }],
];

export function roleOf(key: string): FileRole {
  for (const [re, r] of CATALOGUE) if (re.test(key)) return r;
  return { role: 'other', steps: [], what: '', made: '', read: '' };
}

/** What each step reads and makes, as a table on the Files page and as the strip on top of each step. A file is a
 *  record's key (opens in Files) or, with a slash and no extension known as a record, a kind of media file. */
export interface StepFiles {
  step: StepId;
  reads: { what: string; file?: string; from?: StepId }[];
  model: string;
  does: string; // the model, in two or three words, for the one-line strip
  gives: string; // what it makes, the same way
  makes: { what: string; file?: string }[];
  sent: string[]; // where the exact requests are kept
  feeds: StepId[];
}

export const PIPELINE: StepFiles[] = [
  {
    step: 'story',
    reads: [{ what: 'The poem and the shot list, written by hand', file: 'film/film.py' }],
    model: 'No model: the shots are written by hand',
    does: 'Written by hand',
    gives: 'the screenplay and the shot list',
    makes: [{ what: 'The screenplay, to read', file: 'film/screenplay.md' }, { what: 'The shot list as data', file: 'film/shots.json' }],
    sent: [],
    feeds: ['cast', 'frames', 'clips', 'sound'],
  },
  {
    step: 'cast',
    reads: [
      { what: 'Each character’s look (LIBAI), in the sheet prompt', file: 'film/film.py', from: 'story' },
      { what: 'Characters added on the site, and the shots tagged with them', file: 'production.json' },
    ],
    model: 'Image model (one sheet per character)',
    does: 'image model',
    gives: 'a sheet per character',
    makes: [{ what: 'Reference sheet', file: 'stills/REF_<character>.png' }],
    sent: ['journal/attempts.json'],
    feeds: ['frames', 'clips'],
  },
  {
    step: 'frames',
    reads: [
      { what: 'The shot’s picture text', file: 'film/film.py', from: 'story' },
      { what: 'The look: lead, the shot’s grade, tail', from: 'cast' },
      { what: 'The sheets of the characters in the shot', from: 'cast' },
      { what: 'The model for each frame', file: 'production.json' },
    ],
    model: 'Image model (one key frame per shot; a second pose for some)',
    does: 'image model',
    gives: 'a key frame per shot',
    makes: [{ what: 'Key frame', file: 'stills/<shot>.png' }],
    sent: ['journal/attempts.json', 'notes/prompts.json', 'stills/prompts.json'],
    feeds: ['clips', 'screening'],
  },
  {
    step: 'clips',
    reads: [
      { what: 'The key frame, as the first frame', from: 'frames' },
      { what: 'The shot’s motion text and camera', file: 'film/film.py', from: 'story' },
      { what: 'The shot’s length', file: 'timeline.json', from: 'sound' },
      { what: 'Sheets and the line’s recording (reference routes only)', from: 'cast' },
    ],
    model: 'Video model (one clip per shot, no sound)',
    does: 'video model',
    gives: 'a clip per shot',
    makes: [{ what: 'Clip', file: 'clips/<shot>.mp4' }],
    sent: ['journal/attempts.json', 'notes/clip_prompts.json'],
    feeds: ['screening'],
  },
  {
    step: 'sound',
    reads: [
      { what: 'The poem, how each line is read, the dialogue, the music cues', file: 'film/film.py', from: 'story' },
      { what: 'The voice and music models, deliveries, levels', file: 'production.json' },
    ],
    model: 'Speech model → checked by ear; music model → ranked against the cue',
    does: 'speech and music models',
    gives: 'the lines, the score, subtitles, the timing',
    makes: [
      { what: 'The lines in use, split into parts', file: 'voice/voice.json' },
      { what: 'The cut, timed to the lines', file: 'timeline.json' },
      { what: 'Music takes, ranked', file: 'score/score.json' },
      { what: 'Subtitles', file: 'film/subtitles.srt' },
    ],
    sent: ['journal/attempts.json'],
    feeds: ['clips', 'screening'],
  },
  {
    step: 'screening',
    reads: [
      { what: 'The cut', file: 'timeline.json', from: 'sound' },
      { what: 'Clips', from: 'clips' },
      { what: 'Voice, music, effects', from: 'sound' },
    ],
    model: 'No model: mixed and edited on the studio’s machine',
    does: 'edited and mixed, no model',
    gives: 'the film',
    makes: [{ what: 'The film', file: 'renders/' }, { what: 'Loudness report', file: 'mix/mix.json' }],
    sent: [],
    feeds: [],
  },
];

export const pipelineOf = (step: StepId) => PIPELINE.find((p) => p.step === step)!;
