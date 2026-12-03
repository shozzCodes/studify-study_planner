import { AlertCircle } from "lucide-react";
import type { UseQueryResult } from "@tanstack/react-query";
import type * as React from "react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <EmptyState
      icon={<AlertCircle />}
      title="Something went wrong"
      description={message}
      action={onRetry && <Button variant="outline" onClick={onRetry}>Try again</Button>}
    />
  );
}

/** Shows a skeleton while loading, an error with retry on failure, otherwise the data. */
export function QueryState<T>({ query, loading, children }: {
  query: UseQueryResult<T>;
  loading: React.ReactNode;
  children: (data: T) => React.ReactNode;
}) {
  if (query.isPending) return <>{loading}</>;
  if (query.isError) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />;
  return <>{children(query.data)}</>;
}
