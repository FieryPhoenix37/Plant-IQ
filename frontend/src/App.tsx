import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppShell } from "./components/layout/AppShell";
import { Overview } from "./pages/Overview";
import { Explore } from "./pages/Explore";
import { Compare } from "./pages/Compare";
import { Methods } from "./pages/Methods";
import "./styles/globals.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 60_000,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppShell>
        {(section) => {
          if (section === "overview") return <Overview />;
          if (section === "explore") return <Explore />;
          if (section === "compare") return <Compare />;
          if (section === "methods") return <Methods />;
          return null;
        }}
      </AppShell>
    </QueryClientProvider>
  );
}
