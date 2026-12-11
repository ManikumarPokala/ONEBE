import { useQuery } from "@tanstack/react-query";

import { api, ROLE_LABELS, type User } from "../api";
import { S19ReviewList, type ReviewQueueRow } from "../screens/S19ReviewList/S19ReviewList";
import { S22AccessDenied } from "../screens/S22AccessDenied/S22AccessDenied";
import { fetchAllCourseSummaries, formatGameName, toCourseListItem } from "./courseHelpers";
import { ShellLayout } from "./ShellLayout";

/** Live Domain Reviewer queue (`/review`) listing courses waiting in `in_review`. */
export function ReviewListPage({ user }: { user: User }) {
  const isReviewer = user.roles.includes("reviewer");

  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
    enabled: isReviewer,
  });

  const coursesQuery = useQuery({
    queryKey: ["review-queue"],
    queryFn: fetchAllCourseSummaries,
    enabled: isReviewer,
  });

  if (!isReviewer) {
    return (
      <ShellLayout user={user}>
        <S22AccessDenied page="Review" roles={user.roles.map((r) => ROLE_LABELS[r])} />
      </ShellLayout>
    );
  }

  const inReview = (coursesQuery.data ?? []).filter((course) => course.status === "in_review");
  const queue: ReviewQueueRow[] = inReview.map((course) => ({
    course: toCourseListItem(course),
    designer: "Course Designer",
    waitingSince: course.updated_at,
    round: 1,
  }));

  const loadState = coursesQuery.isError ? "error" : coursesQuery.isPending ? "loading" : "ready";

  return (
    <ShellLayout user={user}>
      <S19ReviewList
        state={loadState}
        queue={queue}
        gameName={(gameId) => formatGameName(packsQuery.data, gameId)}
        now={new Date().toISOString()}
        onRetry={() => {
          void packsQuery.refetch();
          void coursesQuery.refetch();
        }}
      />
    </ShellLayout>
  );
}
