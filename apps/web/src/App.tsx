import { Route, Routes } from "react-router";

import { RequireAuth } from "./auth";
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { SignIn } from "./pages/SignIn";

export function App() {
  return (
    <Routes>
      <Route path="/sign-in" element={<SignIn />} />
      <Route path="/" element={<RequireAuth>{(user) => <Home user={user} />}</RequireAuth>} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
