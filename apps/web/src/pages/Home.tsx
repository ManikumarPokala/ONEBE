import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";

import { api, type CourseSummary, type User } from "../api";
import type { CourseListItem } from "../screens/fixtures";
import { S02Dashboard, type DashboardFilters } from "../screens/S02Dashboard/S02Dashboard";
import { ShellLayout } from "./ShellLayout";

const EMPTY_FILTERS: DashboardFilters = { status: "", game: "", query: "" };

function toCourseListItem(item: CourseSummary): CourseListItem {
  return {
    ...item,
    game_patch_version: item.game_patch_version ?? "",
  };
}

export function Home({ user }: { user: User }) {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<DashboardFilters>(EMPTY_FILTERS);

  const packsQuery = useQuery({
    queryKey: ["game-packs"],
    queryFn: api.listGamePacks,
  });

  const coursesQuery = useInfiniteQuery({
    queryKey: ["courses"],
    queryFn: ({ pageParam }) => api.listCourses(pageParam ? { cursor: pageParam } : undefined),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    refetchInterval: (query) => {
      const pages = query.state.data?.pages ?? [];
      const hasActive = pages.some((p) =>
        p.items.some((item) => item.status === "planning" || item.status === "generating"),
      );
      return hasActive ? 1000 : false;
    },
  });

  const items: CourseListItem[] =
    coursesQuery.data?.pages.flatMap((page) => page.items.map(toCourseListItem)) ?? [];

  const loadState = coursesQuery.isError ? "error" : coursesQuery.isPending ? "loading" : "ready";

  return (
    <ShellLayout user={user}>
      <S02Dashboard
        user={user}
        state={loadState}
        courses={items}
        gamePacks={packsQuery.data ?? []}
        filters={filters}
        hasMore={coursesQuery.hasNextPage}
        now={new Date().toISOString()}
        onFiltersChange={setFilters}
        onClearFilters={() => {
          setFilters(EMPTY_FILTERS);
        }}
        onLoadMore={() => {
          void coursesQuery.fetchNextPage();
        }}
        onRetry={() => {
          void coursesQuery.refetch();
          void packsQuery.refetch();
        }}
        onNewCourse={() => {
          void navigate("/courses/new");
        }}
      />
    </ShellLayout>
  );
}
