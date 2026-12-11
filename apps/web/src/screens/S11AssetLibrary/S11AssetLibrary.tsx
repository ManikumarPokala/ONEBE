import { Link } from "react-router";

import {
  Button,
  EmptyState,
  Icon,
  icons,
  LinkButton,
  PageHeader,
  Select,
  Table,
  TextField,
  type TableColumn,
} from "../../components";
import type { AssetKind, AssetRow } from "../fixtures";
import { formatDay } from "../format";
import { LoadError } from "../shared/parts";
import type { LoadState } from "../types";
import "../../components/internal/utilities.css";
import "../screens.css";
import "./S11AssetLibrary.css";

export interface AssetFilters {
  course: string;
  kind: AssetKind | "";
  query: string;
}

export interface S11AssetLibraryProps {
  state: LoadState;
  /**
   * The media listing exists (Phase 5). Until then (gap G11) the library says when media arrives,
   * instead of showing a broken or empty table.
   */
  listingAvailable?: boolean;
  assets: readonly AssetRow[];
  /** Courses for the course filter. */
  courses: readonly { id: string; title: string }[];
  filters?: AssetFilters;
  onFiltersChange?: (filters: AssetFilters) => void;
  onClearFilters?: () => void;
  onRetry?: () => void;
}

const KIND_LABELS: Record<AssetKind, string> = {
  video: "Video",
  slides: "Slides",
  handout: "Handout",
  diagram: "Diagram",
  subtitles: "Subtitles",
};

const KIND_ICONS = {
  video: icons.video,
  slides: icons.slides,
  handout: icons.handout,
  diagram: icons.diagram,
  subtitles: icons.subtitles,
} as const;

const NO_FILTERS: AssetFilters = { course: "", kind: "", query: "" };

/**
 * S11 Asset library (WIREFRAMES §2): every generated file as a list, not a thumbnail grid, so type,
 * course and where it is used scan quickly. Each row has Preview (S13) and a link to where it is used.
 */
export function S11AssetLibrary({
  state,
  listingAvailable = true,
  assets,
  courses,
  filters = NO_FILTERS,
  onFiltersChange,
  onClearFilters,
  onRetry,
}: S11AssetLibraryProps) {
  const query = filters.query.trim().toLowerCase();
  const visible = assets.filter(
    (asset) =>
      (!filters.course || asset.course_id === filters.course) &&
      (!filters.kind || asset.kind === filters.kind) &&
      (!query || asset.name.toLowerCase().includes(query)),
  );
  const filtered = filters.course !== "" || filters.kind !== "" || query !== "";
  const setFilter = (patch: Partial<AssetFilters>) => onFiltersChange?.({ ...filters, ...patch });

  const columns: TableColumn<AssetRow>[] = [
    {
      key: "kind",
      header: "Type",
      sortValue: (asset) => KIND_LABELS[asset.kind],
      width: "calc(var(--onebe-space-80) + var(--onebe-space-40))",
      cell: (asset) => (
        <span className="assets-kind">
          <Icon icon={KIND_ICONS[asset.kind]} size="sm" />
          {KIND_LABELS[asset.kind]}
        </span>
      ),
    },
    {
      key: "name",
      header: "Name",
      sortValue: (asset) => asset.name,
      cell: (asset) => (
        <span className="assets-name">
          <span className="screen-strong">{asset.name}</span>
          <span className="screen-caption">{asset.format}</span>
        </span>
      ),
    },
    {
      key: "course",
      header: "Course",
      sortValue: (asset) => asset.course_title,
      cell: (asset) => (
        <Link className="screen-link screen-small" to={`/courses/${asset.course_id}`}>
          {asset.course_title}
        </Link>
      ),
    },
    {
      key: "used",
      header: "Used in",
      cell: (asset) => (
        <Link className="screen-link screen-small" to={asset.used_in.to}>
          {asset.used_in.label}
        </Link>
      ),
    },
    {
      key: "updated",
      header: "Updated",
      sortValue: (asset) => asset.updated_at,
      width: "calc(var(--onebe-space-80) + var(--onebe-space-20))",
      cell: (asset) => <span className="screen-small screen-muted">{formatDay(asset.updated_at)}</span>,
    },
    {
      key: "preview",
      header: "Preview",
      width: "calc(var(--onebe-space-80) + var(--onebe-space-20))",
      cell: (asset) => (
        <LinkButton to={`/courses/${asset.course_id}/preview`} variant="quiet" icon={icons.preview}>
          Preview
          <span className="onebe-visually-hidden"> {asset.name}</span>
        </LinkButton>
      ),
    },
  ];

  const header = (
    <PageHeader title="Assets" meta="Videos, slide decks, handouts, diagrams and subtitles from every course, with where each one is used." />
  );

  if (state === "error") {
    return (
      <div className="screen">
        {header}
        <LoadError title="We couldn't load the asset library." onRetry={onRetry} parent={{ to: "/", label: "Back to courses" }} />
      </div>
    );
  }

  if (!listingAvailable) {
    return (
      <div className="screen">
        {header}
        <div className="screen-empty">
          <EmptyState
            illustration="assets"
            title="Media files appear here after media generation"
            description="Each course's slides, handouts, diagrams, videos and subtitles are listed here once media generation runs for it. Until then, read and check each course's lessons and assessments."
            action={
              <LinkButton to="/" variant="secondary" icon={icons.courses}>
                Go to courses
              </LinkButton>
            }
          />
        </div>
      </div>
    );
  }

  if (state === "ready" && assets.length === 0) {
    return (
      <div className="screen">
        {header}
        <div className="screen-empty">
          <EmptyState
            illustration="assets"
            title="No media files yet"
            description="A course's media is made after its lessons are written. Courses that have been through media generation list their files here."
            action={
              <LinkButton to="/" variant="secondary" icon={icons.courses}>
                Go to courses
              </LinkButton>
            }
          />
        </div>
      </div>
    );
  }

  return (
    <div className="screen">
      {header}
      <section className="screen-stack" aria-labelledby="asset-list">
        <div className="screen-toolbar">
          <h2 id="asset-list" className="screen-section-title">
            {state === "ready" ? `${String(visible.length)} of ${String(assets.length)} files` : "Files"}
          </h2>
          <div className="screen-filters">
            <Select
              label="Course"
              value={filters.course}
              placeholder="Any course"
              options={courses.map((c) => ({ value: c.id, label: c.title }))}
              onChange={(event) => {
                setFilter({ course: event.target.value });
              }}
            />
            <Select
              label="Type"
              value={filters.kind}
              placeholder="Any type"
              options={(Object.keys(KIND_LABELS) as AssetKind[]).map((kind) => ({ value: kind, label: KIND_LABELS[kind] }))}
              onChange={(event) => {
                setFilter({ kind: event.target.value as AssetKind | "" });
              }}
            />
            <TextField
              type="search"
              label="Search files"
              value={filters.query}
              placeholder="File name"
              onChange={(event) => {
                setFilter({ query: event.target.value });
              }}
            />
          </div>
        </div>
        <Table
          caption="Media files"
          captionHidden
          columns={columns}
          rows={visible}
          rowKey={(asset) => asset.id}
          state={state === "loading" ? "loading" : "ready"}
          loadingRows={7}
          defaultSort={{ key: "updated", direction: "descending" }}
          empty={
            filtered ? (
              <EmptyState
                illustration="results"
                headingLevel={3}
                title="No files match these filters"
                description="Try another course or type, or clear the filters to see every file."
                action={
                  <Button variant="secondary" onClick={onClearFilters}>
                    Clear filters
                  </Button>
                }
              />
            ) : null
          }
        />
      </section>
    </div>
  );
}
