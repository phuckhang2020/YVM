import { useCallback, useEffect, useRef, useState } from "react";
import { api, unwrap, type VideoCard } from "../api/client";

const PAGE_SIZE = 24;

/** Pages through /me/videos for a category and/or search query. */
export function usePagedVideos(query: { category_id?: number; q?: string }) {
  const [items, setItems] = useState<VideoCard[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<unknown>();
  const run = useRef(0);
  const key = `${query.category_id ?? ""}|${query.q ?? ""}`;

  const fetchPage = useCallback(
    async (p: number) => {
      return unwrap(
        await api.GET("/api/v1/me/videos", {
          params: { query: { category_id: query.category_id, q: query.q || undefined, page: p, page_size: PAGE_SIZE } },
        }),
      );
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [key],
  );

  const reset = useCallback(() => {
    const id = ++run.current;
    setLoading(true);
    setError(undefined);
    setItems([]);
    fetchPage(1)
      .then((r) => {
        if (id !== run.current) return;
        setItems(r.items);
        setTotal(r.total);
        setPage(1);
      })
      .catch((e) => id === run.current && setError(e))
      .finally(() => id === run.current && setLoading(false));
  }, [fetchPage]);

  useEffect(reset, [reset]);

  const loadMore = useCallback(() => {
    if (loadingMore || items.length >= total) return;
    const id = run.current;
    setLoadingMore(true);
    fetchPage(page + 1)
      .then((r) => {
        if (id !== run.current) return;
        setItems((prev) => [...prev, ...r.items.filter((v) => !prev.some((p) => p.id === v.id))]);
        setTotal(r.total);
        setPage(page + 1);
      })
      .catch(() => undefined)
      .finally(() => setLoadingMore(false));
  }, [fetchPage, items.length, loadingMore, page, total]);

  return { items, total, loading, loadingMore, error, hasMore: items.length < total, loadMore, reload: reset };
}
