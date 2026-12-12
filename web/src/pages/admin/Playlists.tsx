import { useEffect, useMemo, useState, type FormEvent } from "react";
import { adminApi, errorMessage, unwrap, type AdminPlaylist, type AdminProfile, type AdminVideo } from "../../api/client";
import { Avatar, Modal, Spinner } from "../../components/ui";
import { formatDuration } from "../../lib/format";
import { useAsync } from "../../lib/useAsync";
import { Badge, Button, Card, ConfirmDialog, Field, PageTitle, inputClass, useToast } from "./kit";
import { useI18n } from "../../i18n";

export default function Playlists() {
  const { t } = useI18n();
  const toast = useToast();
  const data = useAsync(async () => {
    const [playlists, profiles] = await Promise.all([
      adminApi.GET("/api/v1/admin/playlists").then(unwrap),
      adminApi.GET("/api/v1/admin/profiles").then(unwrap),
    ]);
    return { playlists, profiles };
  }, []);
  const [playlists, setPlaylists] = useState<AdminPlaylist[]>([]);
  const [editing, setEditing] = useState<AdminPlaylist | "new" | null>(null);
  const [deleting, setDeleting] = useState<AdminPlaylist | null>(null);

  useEffect(() => {
    if (data.data) setPlaylists(data.data.playlists);
  }, [data.data]);
  const profiles = data.data?.profiles ?? [];

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      const r = await adminApi.DELETE("/api/v1/admin/playlists/{playlist_id}", {
        params: { path: { playlist_id: deleting.id } },
      });
      if (!r.response.ok) unwrap(r);
      setPlaylists((l) => l.filter((p) => p.id !== deleting.id));
      toast(t("pl.deleted"));
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setDeleting(null);
    }
  };

  return (
    <>
      <PageTitle
        title={t("admin.playlists")}
        action={
          <Button variant="primary" onClick={() => setEditing("new")}>
            {t("pl.add")}
          </Button>
        }
      />
      <p className="mb-4 text-sm text-muted">{t("pl.intro")}</p>
      {data.loading && !data.data ? (
        <Spinner />
      ) : playlists.length === 0 ? (
        <Card className="text-center text-sm text-muted">{t("pl.empty")}</Card>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {playlists.map((p) => (
            <li key={p.id}>
              <Card className="flex h-full gap-3">
                <div className="aspect-video w-32 shrink-0 overflow-hidden rounded-lg bg-surface-2">
                  {p.thumb_url && <img src={p.thumb_url} alt="" className="h-full w-full object-cover" />}
                </div>
                <div className="flex min-w-0 flex-1 flex-col">
                  <p className="truncate font-semibold">{p.name}</p>
                  <p className="text-sm text-muted">{t("common.videos", { n: p.video_ids.length })}</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {p.profile_ids.length === 0 ? (
                      <Badge tone="yellow">{t("pl.noProfiles")}</Badge>
                    ) : (
                      p.profile_ids.map((id) => <Badge key={id}>{profiles.find((x) => x.id === id)?.name ?? id}</Badge>)
                    )}
                  </div>
                  <div className="mt-auto flex gap-2 pt-3">
                    <Button className="flex-1 !py-1.5" onClick={() => setEditing(p)}>
                      {t("common.edit")}
                    </Button>
                    <Button className="!py-1.5" variant="ghost" onClick={() => setDeleting(p)}>
                      {t("common.delete")}
                    </Button>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <PlaylistForm
        target={editing}
        profiles={profiles}
        onClose={() => setEditing(null)}
        onSaved={(p, isNew) => {
          setPlaylists((l) => (isNew ? [...l, p] : l.map((x) => (x.id === p.id ? p : x))));
          setEditing(null);
          toast(isNew ? t("pl.created") : t("common.saved"));
        }}
      />
      <ConfirmDialog
        open={!!deleting}
        title={t("pl.deleteTitle")}
        message={t("pl.deleteMessage", { name: deleting?.name ?? "" })}
        confirmLabel={t("common.delete")}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}

function PlaylistForm({
  target,
  profiles,
  onClose,
  onSaved,
}: {
  target: AdminPlaylist | "new" | null;
  profiles: AdminProfile[];
  onClose: () => void;
  onSaved: (p: AdminPlaylist, isNew: boolean) => void;
}) {
  const { t } = useI18n();
  const isNew = target === "new";
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [profileIds, setProfileIds] = useState<number[]>([]);
  const [videos, setVideos] = useState<AdminVideo[]>([]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<AdminVideo[]>([]);
  const [searching, setSearching] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  // Load the playlist's videos (titles and thumbnails) when the editor opens.
  useEffect(() => {
    if (!target) return;
    const p = target === "new" ? null : target;
    setName(p?.name ?? "");
    setDescription(p?.description ?? "");
    setProfileIds(p?.profile_ids ?? []);
    setQuery("");
    setError(undefined);
    setVideos([]);
    if (p && p.video_ids.length) {
      void Promise.all(
        p.video_ids.map((id) =>
          adminApi
            .GET("/api/v1/admin/videos/{video_id}", { params: { path: { video_id: id } } })
            .then(unwrap)
            .catch(() => null),
        ),
      ).then((list) => setVideos(list.filter((v): v is AdminVideo => !!v)));
    }
  }, [target]);

  // Search the library as the parent types.
  useEffect(() => {
    if (!target) return;
    let cancelled = false;
    setSearching(true);
    const timer = window.setTimeout(async () => {
      try {
        const page = unwrap(
          await adminApi.GET("/api/v1/admin/videos", { params: { query: { q: query || undefined, page_size: 20 } } }),
        );
        if (!cancelled) setResults(page.items);
      } catch {
        if (!cancelled) setResults([]);
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query, target]);

  const inList = useMemo(() => new Set(videos.map((v) => v.id)), [videos]);
  const move = (index: number, delta: number) =>
    setVideos((list) => {
      const next = [...list];
      const [item] = next.splice(index, 1);
      next.splice(index + delta, 0, item);
      return next;
    });
  const toggleProfile = (id: number) =>
    setProfileIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    const body = {
      name: name.trim(),
      description: description.trim() || null,
      video_ids: videos.map((v) => v.id),
      profile_ids: profileIds,
    };
    try {
      const saved =
        target === "new"
          ? unwrap(await adminApi.POST("/api/v1/admin/playlists", { body: { ...body, sort_order: 0 } }))
          : unwrap(
              await adminApi.PATCH("/api/v1/admin/playlists/{playlist_id}", {
                params: { path: { playlist_id: (target as AdminPlaylist).id } },
                body,
              }),
            );
      onSaved(saved, isNew);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const children = profiles.filter((p) => !p.all_categories);
  return (
    <Modal open={!!target} onClose={onClose} title={isNew ? t("pl.new") : t("pl.edit")}>
      <form onSubmit={save} className="-mx-1 max-h-[72vh] overflow-y-auto px-1">
        <Field label={t("common.name")}>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t("pl.namePlaceholder")} className={inputClass} required />
        </Field>
        <Field label={t("pl.description")}>
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={2} className={inputClass} />
        </Field>
        <Field label={t("pl.profiles")} hint={t("pl.profilesHint")} group>
          <div className="flex flex-wrap gap-2">
            {children.map((p) => (
              <button
                key={p.id}
                type="button"
                aria-pressed={profileIds.includes(p.id)}
                onClick={() => toggleProfile(p.id)}
                className={`inline-flex items-center gap-2 rounded-full py-1 pl-1 pr-3 text-sm font-medium ${
                  profileIds.includes(p.id) ? "bg-fg text-bg" : "bg-surface-2 hover:bg-line"
                }`}
              >
                <Avatar id={p.id} name={p.name} avatar={p.avatar} size={24} />
                {p.name}
              </button>
            ))}
          </div>
        </Field>

        <Field label={t("pl.videos", { n: videos.length })} group>
          {videos.length === 0 ? (
            <p className="text-sm text-muted">{t("pl.noVideos")}</p>
          ) : (
            <ol className="flex flex-col gap-1.5">
              {videos.map((v, i) => (
                <li key={v.id} className="flex items-center gap-2 rounded-lg bg-surface-2 p-1.5">
                  <span className="w-5 text-center text-xs text-muted">{i + 1}</span>
                  <img src={v.thumb_url} alt="" className="aspect-video w-16 shrink-0 rounded object-cover" />
                  <span className="min-w-0 flex-1 truncate text-sm">{v.title}</span>
                  <button type="button" disabled={i === 0} onClick={() => move(i, -1)} aria-label={t("cat.up")} className="rounded px-1.5 py-1 hover:bg-line disabled:opacity-30">
                    ↑
                  </button>
                  <button type="button" disabled={i === videos.length - 1} onClick={() => move(i, 1)} aria-label={t("cat.down")} className="rounded px-1.5 py-1 hover:bg-line disabled:opacity-30">
                    ↓
                  </button>
                  <button type="button" onClick={() => setVideos((l) => l.filter((x) => x.id !== v.id))} aria-label={t("pl.remove")} className="rounded px-1.5 py-1 hover:bg-line">
                    ✕
                  </button>
                </li>
              ))}
            </ol>
          )}
        </Field>

        <Field label={t("pl.addVideos")} group>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("pl.searchPlaceholder")}
            aria-label={t("pl.searchPlaceholder")}
            className={inputClass}
          />
          <ul className="mt-2 flex max-h-56 flex-col gap-1 overflow-y-auto">
            {searching && results.length === 0 && <Spinner />}
            {results.map((v) => (
              <li key={v.id}>
                <button
                  type="button"
                  disabled={inList.has(v.id)}
                  onClick={() => setVideos((l) => [...l, v])}
                  className="flex w-full items-center gap-2 rounded-lg p-1.5 text-left hover:bg-surface-2 disabled:opacity-50"
                >
                  <img src={v.thumb_url} alt="" className="aspect-video w-16 shrink-0 rounded object-cover" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm">{v.title}</span>
                    <span className="block text-xs text-muted">{formatDuration(v.duration_sec)}</span>
                  </span>
                  <span className="shrink-0 text-sm font-semibold">{inList.has(v.id) ? t("pl.inList") : "+"}</span>
                </button>
              </li>
            ))}
          </ul>
        </Field>

        {error && <p className="mb-3 text-sm text-[#ff8589]">{error}</p>}
        <Button type="submit" variant="primary" className="w-full" disabled={busy || !name.trim()}>
          {isNew ? t("common.create") : t("common.save")}
        </Button>
      </form>
    </Modal>
  );
}
