import {
  AssetsIllustration,
  CoursesIllustration,
  HistoryIllustration,
  ResultsIllustration,
  ReviewIllustration,
} from "./illustrations";

/** Empty-state illustrations by name (E15-S05). */
export const ILLUSTRATIONS = {
  courses: CoursesIllustration,
  review: ReviewIllustration,
  assets: AssetsIllustration,
  history: HistoryIllustration,
  results: ResultsIllustration,
} as const;

export type IllustrationName = keyof typeof ILLUSTRATIONS;
