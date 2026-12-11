import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { adminApi, errorMessage, unwrap, type AdminVideo, type Category } from "../../api/client";
import { Modal, Spinner, Toggle } from "../../components/ui";
import { formatDuration } from "../../lib/format";
import { Badge, Button, Card, CategoryPicker, ConfirmDialog, Field, PageTitle, formatBytes, inputClass, useToast } from "./kit";
import { useI18n } from "../../i18n";

const PAGE_SIZE = 30;

export default function Library() {
  const { t } = useI18n();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [categoryId, setCategoryId] = useState<number | "">("");
  const [hiddenFilter, setHiddenFilter] = useState<"" | "true" | "false">("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [items, setItems] = useState<AdminVideo[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<AdminVideo | null>(null);
  const [deleting, setDeleting] = useState<AdminVideo | null>(null);
  const run = useRef(0);

  const fetchPage = useCallback(
    async (p: number) =>
      unwrap(
        await adminApi.GET("/api/v1/admin/videos", {
          params: {
            query: {
              q: query || undefined,
              category_id: categoryId === "" ? undefined : categoryId,
              hidden: hiddenFilter === "" ? undefined : hiddenFilter === "true",
              page: p,
              page_size: PAGE_SIZE,
            },
          },
        }),
      ),
    [query, categoryId, hiddenFilter],
  );

  const reload = useCallback(() => {
    const id = ++run.current;
    setLoading(true);
    fetchPage(1)
      .then((r) => {
        if (id !== run.current) return;
        setItems(r.items);
        setTotal(r.total);
        setPage(1);
      })
      .catch((err) => toast(errorMessage(err), "error"))
      .finally(() => id === run.current && setLoading(false));
  }, [fetchPage, toast]);

  useEffect(reload, [reload]);
  useEffect(() => {
    adminApi.GET("/api/v1/admin/categories").then(unwrap).then(setCategories).catch(() => undefined);
  }, []);

  // /admin/library?video=12 opens that video (link from the download queue)
  useEffect(() => {
    const vid = Number(params.get("video"));
    if (!vid) return;
    adminApi
      .GET("/api/v1/admin/videos/{video_id}", { params: { path: { video_id: vid } } })
      .then(unwrap)
      .then(setEditing)
      .catch(() => undefined);
    setParams({}, { replace: true });
  }, [params, setParams]);

  const loadMore = async () => {
    const r = await fetchPage(page + 1);
    setItems((prev) => [...prev, ...r.items]);
    setTotal(r.total);
    setPage(page + 1);
  };

  const replace = (v: AdminVideo) => setItems((list) => list.map((x) => (x.id === v.id ? v : x)));

  const toggleHidden = async (v: AdminVideo) => {
    try {
      const updated = unwrap(
        await adminApi.PATCH("/api/v1/admin/videos/{video_id}", { params: { path: { video_id: v.id } }, body: { hidden: !v.hidden } }),
      );
      replace(updated);
      toast(updated.hidden ? t("lib.hiddenToast") : t("lib.shownToast"));
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      const r = await adminApi.DELETE("/api/v1/admin/videos/{video_id}", { params: { path: { video_id: deleting.id } } });
      if (!r.response.ok) unwrap(r);
      setItems((list) => list.filter((x) => x.id !== deleting.id));
      setTotal((t) => t - 1);
      toast(t("lib.deletedToast"));
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setDeleting(null);
    }
  };

  const search = (e: FormEvent) => {
    e.preventDefault();
    setQuery(q.trim());
  };

  return (
    <>
      <PageTitle title={t("admin.library")} action={<span className="text-sm text-muted">{t("common.videos", { n: total })}</span>} />
      <Card className="mb-4 !p-3">
        <form onSubmit={search} className="flex gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("lib.searchPlaceholder")} className={inputClass} />
          <Button type="submit" className="shrink-0">
            {t("common.search")}
          </Button>
        </form>
        <div className="mt-2 grid grid-cols-2 gap-2">
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value === "" ? "" : Number(e.target.value))}
            className={`${inputClass} py-2 text-sm`}
            aria-label={t("lib.filterCategory")}
          >
            <option value="">{t("lib.anyCategory")}</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            value={hiddenFilter}
            onChange={(e) => setHiddenFilter(e.target.value as "" | "true" | "false")}
            className={`${inputClass} py-2 text-sm`}
            aria-label={t("lib.filterState")}
          >
            <option value="">{t("lib.shownAndHidden")}</option>
            <option value="false">{t("lib.shownOnly")}</option>
            <option value="true">{t("lib.hiddenOnly")}</option>
          </select>
        </div>
      </Card>

      {loading ? (
        <Spinner />
      ) : items.length === 0 ? (
        <Card className="text-center text-sm text-muted">{t("lib.empty")}</Card>
      ) : (
        <ul className="space-y-2">
          {items.map((v) => (
            <li key={v.id}>
              <Card className="flex gap-3 !p-3">
                <a href={v.stream_url} target="_blank" rel="noreferrer" className="relative aspect-video w-32 shrink-0 overflow-hidden rounded-lg bg-surface-2 sm:w-44">
                  <img src={v.thumb_url} alt="" loading="lazy" className={`h-full w-full object-cover ${v.hidden ? "opacity-40" : ""}`} />
                  {v.duration_sec ? (
                    <span className="absolute bottom-1 right-1 rounded bg-black/80 px-1 text-[11px]">{formatDuration(v.duration_sec)}</span>
                  ) : null}
                </a>
                <div className="min-w-0 flex-1">
                  <p className="line-clamp-2 text-sm font-semibold">{v.title}</p>
                  <p className="mt-0.5 truncate text-xs text-muted">
                    {v.channel_name} · {v.height ? `${v.height}p` : ""} · {formatBytes(v.filesize)}
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {v.hidden && <Badge tone="red">{t("lib.hidden")}</Badge>}
                    {v.status === "missing_file" && <Badge tone="red">{t("lib.missingFile")}</Badge>}
                    {v.categories.length === 0 && <Badge tone="yellow">{t("lib.noCategory")}</Badge>}
                    {v.categories.map((c) => (
                      <Badge key={c.id}>{c.name}</Badge>
                    ))}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    <Button className="!px-3 !py-1.5" onClick={() => setEditing(v)}>
                      {t("common.edit")}
                    </Button>
                    <Button className="!px-3 !py-1.5" variant="ghost" onClick={() => toggleHidden(v)}>
                      {v.hidden ? t("lib.show") : t("lib.hide")}
                    </Button>
                    <Button className="!px-3 !py-1.5" variant="ghost" onClick={() => setDeleting(v)}>
                      {t("common.delete")}
                    </Button>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
      {items.length < total && !loading && (
        <Button className="mt-4 w-full" onClick={loadMore}>
          {t("common.seeMore")}
        </Button>
      )}

      <EditVideo
        video={editing}
        categories={categories}
        onClose={() => setEditing(null)}
        onSaved={(v) => {
          replace(v);
          setEditing(null);
          toast(t("common.saved"));
        }}
      />
      <ConfirmDialog
        open={!!deleting}
        title={t("lib.deleteTitle")}
        message={t("lib.deleteMessage", { title: deleting?.title ?? "" })}
        confirmLabel={t("common.delete")}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}

function EditVideo({
  video,
  categories,
  onClose,
  onSaved,
}: {
  video: AdminVideo | null;
  categories: Category[];
  onClose: () => void;
  onSaved: (v: AdminVideo) => void;
}) {
  const { t } = useI18n();
  const [title, setTitle] = useState("");
  const [ids, setIds] = useState<number[]>([]);
  const [hidden, setHidden] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    if (!video) return;
    setTitle(video.title);
    setIds(video.categories.map((c) => c.id));
    setHidden(video.hidden);
    setError(undefined);
  }, [video]);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    if (!video) return;
    setBusy(true);
    try {
      onSaved(
        unwrap(
          await adminApi.PATCH("/api/v1/admin/videos/{video_id}", {
            params: { path: { video_id: video.id } },
            body: { title: title.trim(), category_ids: ids, hidden },
          }),
        ),
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={!!video} onClose={onClose} title={t("lib.editTitle")}>
      <form onSubmit={save} className="max-h-[70vh] overflow-y-auto">
        <Field label={t("common.title")}>
          <input value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} required />
        </Field>
        <Field label={t("common.categories")} group>
          <CategoryPicker categories={categories} value={ids} onChange={setIds} />
        </Field>
        <div className="mb-5">
          <Toggle label={t("lib.hideForAll")} checked={hidden} onChange={setHidden} />
        </div>
        {error && <p className="mb-3 text-sm text-[#ff8589]">{error}</p>}
        <Button type="submit" variant="primary" className="w-full" disabled={busy || !title.trim()}>
          {t("common.save")}
        </Button>
      </form>
    </Modal>
  );
}
