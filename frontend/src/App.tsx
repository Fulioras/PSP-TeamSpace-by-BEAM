import { Route, Routes } from "react-router-dom";

export default function App() {
  return (
    <Routes>
      <Route path="*" element={<div className="p-8 text-slate-500">TeamSpace is starting up.</div>} />
    </Routes>
  );
}
