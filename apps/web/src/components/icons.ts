/**
 * One icon per meaning across ONEBE (docs/DESIGN_SYSTEM.md section 4).
 *
 * Screens import icons from here, never straight from lucide-react, so a meaning cannot drift to
 * a second icon. Add a row to the design system table and to this map in the same change.
 */
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  AudioLines,
  BookOpen,
  Check,
  ChevronDown,
  CircleAlert,
  CircleCheck,
  CircleDashed,
  CircleDot,
  CircleHelp,
  CircleMinus,
  Clapperboard,
  ClipboardCheck,
  Download,
  FileText,
  GitCompare,
  History,
  House,
  Image,
  Info,
  Link,
  ListChecks,
  ListTree,
  LogIn,
  LogOut,
  Menu,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  RotateCw,
  Route,
  Settings,
  Timer,
  Trash2,
  TriangleAlert,
  X,
  type LucideIcon,
} from "lucide-react";

/** Product meanings (section 4 table). */
export const icons = {
  courses: BookOpen,
  newCourse: Plus,
  review: ClipboardCheck,
  assets: Image,
  history: History,
  settings: Settings,
  signIn: LogIn,
  signOut: LogOut,
  home: House,
  plan: ListTree,
  generate: Play,
  regenerate: RefreshCw,
  lesson: FileText,
  assessment: ListChecks,
  video: Clapperboard,
  narration: AudioLines,
  diagram: Route,
  source: Link,
  unverified: CircleHelp,
  error: CircleAlert,
  success: CircleCheck,
  warning: TriangleAlert,
  info: Info,
  download: Download,
  edit: Pencil,
  delete: Trash2,
  versionHistory: GitCompare,
  /* Interface controls (section 4, "Interface controls" table). */
  menu: Menu,
  close: X,
  expand: ChevronDown,
  checked: Check,
  sortable: ArrowUpDown,
  sortAscending: ArrowUp,
  sortDescending: ArrowDown,
  stepPending: CircleDashed,
  stepRunning: CircleDot,
  stepSkipped: CircleMinus,
  elapsed: Timer,
  resume: RotateCw,
} as const satisfies Record<string, LucideIcon>;

export type IconName = keyof typeof icons;

/** Sizes from tokens (icon.size.*): 16 inline with small text, 20 in controls, 24 in empty states. */
export const iconSize = { sm: 16, md: 20, lg: 24 } as const;
export const iconStroke = 2;

export type { LucideIcon };
