import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, Navigate, RouterProvider } from "react-router-dom";
import { toast } from "sonner";
import { setTransport } from "../api/client";
import AppProviders from "../app/AppProviders";
import Shell from "../app/Shell";
import ClassLayout from "../features/classroom/ClassLayout";
import ClassworkTab from "../features/classroom/ClassworkTab";
import OverviewTab from "../features/classroom/OverviewTab";
import PeopleTab from "../features/classroom/PeopleTab";
import GradesTab from "../features/grades/GradesTab";
import HomePage from "../features/home/HomePage";
import "../styles/theme.css";
import { mockTransport } from "./mockApi";
import PreviewBar from "./PreviewBar";

setTransport(mockTransport);

const USER = { name: "Marisol Encarnacion", email: "sample.teacher@example.com" };
const later = () => toast("This part comes after you approve the look.");

const router = createMemoryRouter(
  [
    {
      element: <AppProviders user={USER} signOut={later}><Shell /></AppProviders>,
      children: [
        { path: "/dashboard", element: <HomePage onNewClass={later} onEdit={later} onDuplicate={later} /> },
        {
          path: "/classes/:year/:semester/:section/:subject",
          element: <ClassLayout onEdit={later} onDuplicate={later} />,
          children: [
            { path: "overview", element: <OverviewTab /> },
            { path: "classwork", element: <ClassworkTab onAdd={later} onEdit={later} onDelete={later} /> },
            { path: "people", element: <PeopleTab onEnroll={later} onImport={later} onEdit={later} onUnenroll={later} /> },
            { path: "grades", element: <GradesTab onPrint={later} onEmail={later} /> },
          ],
        },
        { path: "/profile", element: <p className="p-10 text-lg">The profile page comes after you approve the look.</p> },
        { path: "*", element: <Navigate to="/dashboard" replace /> },
      ],
    },
  ],
  { initialEntries: [new URLSearchParams(window.location.search).get("page") ?? "/dashboard"] },
);

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <PreviewBar />
    <RouterProvider router={router} />
  </StrictMode>,
);
