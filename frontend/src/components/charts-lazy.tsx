import { lazy, Suspense, type ComponentProps } from "react";
import { Skeleton } from "@/components/ui/card";

/* The chart library is large, so it loads only when a page actually draws a chart. */
const DayBarsImpl = lazy(() => import("./charts").then((m) => ({ default: m.DayBars })));
const DonutImpl = lazy(() => import("./charts").then((m) => ({ default: m.SubjectDonut })));

export function LazyDayBars(props: ComponentProps<typeof DayBarsImpl>) {
  return (
    <Suspense fallback={<div style={{ height: props.height ?? 200 }}><Skeleton className="h-full w-full" /></div>}>
      <DayBarsImpl {...props} />
    </Suspense>
  );
}

export function LazySubjectDonut(props: ComponentProps<typeof DonutImpl>) {
  return (
    <Suspense fallback={<Skeleton className="size-48 rounded-full" />}>
      <DonutImpl {...props} />
    </Suspense>
  );
}
