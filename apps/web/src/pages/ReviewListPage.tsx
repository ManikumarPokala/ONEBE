import { useQuery } from "@tanstack/react-query";

import { api, type User } from "../api";
import { S19ReviewList, type ReviewQueueRow } from "../screens/S19ReviewList/S19ReviewList";
import { fetchAllCourseSummaries, formatGameName, toCourseListItem } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

/** Live Domain Reviewer queue (`/review`) listing courses waiting in `in_review`. */
export function ReviewListPage({ user }: { user: User }) {
  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });

  const coursesQuery = useQuery({
    queryKey: ["review-queue"],
    queryFn: fetchAllCourseSummaries,
  });

  const inReview = (coursesQuery.data ?? []).filter((course) => course.status === "in_review");
  const queue: ReviewQueueRow[] = inReview.map((course) => ({
    course: toCourseListItem(course),
    designer: "Course Designer",
    waitingSince: course.updated_at,
    round: 1,
  }));

  const loadState = coursesQuery.isError ? "error" : coursesQuery.isPending ? "loading" : "ready";
  const newestTimestamp =
    queue.reduce((latest, row) => (row.waitingSince > latest ? row.waitingSince : latest), "") ||
    new Date().toISOString();

  return (
    <ShellLayout user={user}>
      <S19ReviewList
        state={loadState}
        queue={queue}
        gameName={(gameId) => formatGameName(packsQuery.data, gameId)}
        now={newestTimestamp}
        onRetry={() => {
          void packsQuery.refetch();
          void coursesQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}
