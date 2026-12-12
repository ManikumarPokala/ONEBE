import { Route, Routes, useLocation, useNavigate, useSearchParams } from "react-router";

import { RequireAuth } from "./auth";
import { CourseOverviewPage } from "./pages/CourseOverviewPage";
import {
  AssessmentsPage,
  AssetLibraryPage,
  CurriculumPage,
  ExportPage,
  GlobalHistoryPage,
  HistoryPage,
  LessonPage,
  LessonPickerPage,
  PreviewPage,
  ReviewListPage,
  ReviewPage,
  VideoWorkspacePage,
} from "./pages/CourseSubPages";
import { CourseWizardPage } from "./pages/CourseWizardPage";
import { GenerationMonitorPage } from "./pages/GenerationMonitorPage";
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { PlanReviewPage } from "./pages/PlanReviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SignIn } from "./pages/SignIn";
import { roleLabels } from "./screens/format";
import { S22AccessDenied } from "./screens/S22AccessDenied/S22AccessDenied";
import { S23AccountNotAllowed } from "./screens/S23AccountNotAllowed/S23AccountNotAllowed";

function AccountNotAllowedRoute() {
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const stateEmail = (location.state as { email?: unknown } | null)?.email;
  const email =
    typeof stateEmail === "string" && stateEmail.includes("@")
      ? stateEmail
      : (searchParams.get("email") ?? "member@onebe.local");
  return (
    <S23AccountNotAllowed
      email={email}
      onUseAnotherAccount={() => {
        void navigate("/sign-in", { replace: true });
      }}
    />
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/sign-in" element={<SignIn />} />
      <Route path="/account-not-allowed" element={<AccountNotAllowedRoute />} />
      <Route
        path="/access-denied"
        element={
          <RequireAuth>
            {(user) => <S22AccessDenied roles={roleLabels(user.roles)} />}
          </RequireAuth>
        }
      />
      <Route path="/" element={<RequireAuth>{(user) => <Home user={user} />}</RequireAuth>} />
      <Route
        path="/review"
        element={<RequireAuth>{(user) => <ReviewListPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/assets"
        element={<RequireAuth>{(user) => <AssetLibraryPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/history"
        element={<RequireAuth>{(user) => <GlobalHistoryPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/new"
        element={<RequireAuth>{(user) => <CourseWizardPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId"
        element={<RequireAuth>{(user) => <CourseOverviewPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/plan"
        element={<RequireAuth>{(user) => <PlanReviewPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/runs/:runId"
        element={<RequireAuth>{(user) => <GenerationMonitorPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/curriculum"
        element={<RequireAuth>{(user) => <CurriculumPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/lessons"
        element={<RequireAuth>{(user) => <LessonPickerPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/lessons/:lessonId"
        element={<RequireAuth>{(user) => <LessonPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/lessons/:lessonId/video"
        element={<RequireAuth>{(user) => <VideoWorkspacePage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/videos"
        element={<RequireAuth>{(user) => <VideoWorkspacePage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/assessments"
        element={<RequireAuth>{(user) => <AssessmentsPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/review"
        element={<RequireAuth>{(user) => <ReviewPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/preview"
        element={<RequireAuth>{(user) => <PreviewPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/preview/:lessonId"
        element={<RequireAuth>{(user) => <PreviewPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/export"
        element={<RequireAuth>{(user) => <ExportPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/courses/:courseId/history"
        element={<RequireAuth>{(user) => <HistoryPage user={user} />}</RequireAuth>}
      />
      <Route
        path="/settings"
        element={<RequireAuth>{(user) => <SettingsPage user={user} initialTab="users" />}</RequireAuth>}
      />
      <Route
        path="/settings/users"
        element={<RequireAuth>{(user) => <SettingsPage user={user} initialTab="users" />}</RequireAuth>}
      />
      <Route
        path="/settings/game-packs"
        element={<RequireAuth>{(user) => <SettingsPage user={user} initialTab="game-packs" />}</RequireAuth>}
      />
      <Route
        path="/settings/models"
        element={<RequireAuth>{(user) => <SettingsPage user={user} initialTab="models" />}</RequireAuth>}
      />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
