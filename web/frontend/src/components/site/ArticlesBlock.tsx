/** A'zolar maqolalari bloki — chapda katta kartalar, o'ngda ro'yxat. */
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { useLang } from "@/components/ui/LanguageSwitcher";
import { formatDate, mediaUrl } from "@/lib/utils";

export interface ArticleCard {
  id: number;
  slug: string;
  title: string | null;
  excerpt?: string | null;
  cover_image: string | null;
  published_at: string | null;
  author_name: string | null;
  author_photo: string | null;
}

function Avatar({ name, photo }: { name: string | null; photo: string | null }) {
  const src = mediaUrl(photo);
  if (src) return <img src={src} alt="" loading="lazy" className="h-8 w-8 shrink-0 rounded-full object-cover" />;
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-[11px] font-bold text-brand-600">
      {(name ?? "?").slice(0, 1)}
    </span>
  );
}

export function ArticlesBlock({ articles }: { articles: ArticleCard[] }) {
  const { t } = useTranslation();
  const lang = useLang();

  if (!articles.length) return null;

  const featured = articles.slice(0, 6);
  const list = articles.slice(6, 12).length ? articles.slice(6, 12) : articles.slice(0, 5);

  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <div className="grid gap-5 sm:grid-cols-2 lg:col-span-2 xl:grid-cols-3">
        {featured.map((article) => {
          const cover = mediaUrl(article.cover_image);
          return (
            <Link
              key={article.id}
              to={`/news/${article.slug}`}
              className="group flex flex-col overflow-hidden rounded-lg bg-[rgb(var(--surface-muted))] transition-all hover:-translate-y-0.5 hover:shadow-card"
            >
              {cover ? (
                <img
                  src={cover}
                  alt=""
                  loading="lazy"
                  className="h-44 w-full object-cover transition-transform duration-500 group-hover:scale-105"
                />
              ) : (
                <span className="flex h-44 w-full items-center justify-center bg-gradient-to-br from-brand-600 to-brand-400 font-display text-3xl font-black text-white/25">
                  FO
                </span>
              )}

              <span className="flex flex-1 flex-col p-4">
                <span className="text-xs text-[rgb(var(--text-muted))]">{formatDate(article.published_at, lang)}</span>
                <span className="mt-1.5 line-clamp-3 font-display text-[15px] font-bold leading-snug transition-colors group-hover:text-brand-600">
                  {article.title}
                </span>
                {article.author_name && (
                  <span className="mt-auto flex items-center gap-2 pt-4">
                    <Avatar name={article.author_name} photo={article.author_photo} />
                    <span className="truncate text-xs font-medium">{article.author_name}</span>
                  </span>
                )}
              </span>
            </Link>
          );
        })}
      </div>

      <ul className="divide-y divide-[rgb(var(--border))] rounded-lg bg-[rgb(var(--surface-muted))] px-4">
        {list.map((article) => {
          const cover = mediaUrl(article.cover_image);
          return (
            <li key={`side-${article.id}`}>
              <Link to={`/news/${article.slug}`} className="group flex gap-3 py-4">
                {cover ? (
                  <img src={cover} alt="" loading="lazy" className="h-16 w-20 shrink-0 rounded object-cover" />
                ) : (
                  <span className="flex h-16 w-20 shrink-0 items-center justify-center rounded bg-brand-600/10 font-display text-xs font-bold text-brand-600">
                    FO
                  </span>
                )}
                <span className="min-w-0">
                  <span className="block text-xs text-[rgb(var(--text-muted))]">
                    {formatDate(article.published_at, lang)}
                  </span>
                  <span className="mt-0.5 line-clamp-2 block text-sm font-semibold leading-snug transition-colors group-hover:text-brand-600">
                    {article.title}
                  </span>
                  {article.author_name && (
                    <span className="mt-1.5 flex items-center gap-2">
                      <Avatar name={article.author_name} photo={article.author_photo} />
                      <span className="truncate text-xs text-[rgb(var(--text-muted))]">{article.author_name}</span>
                    </span>
                  )}
                </span>
              </Link>
            </li>
          );
        })}
        <li className="py-4">
          <Link to="/articles" className="text-sm font-semibold text-brand-600 hover:underline">
            {t("common.all")} →
          </Link>
        </li>
      </ul>
    </div>
  );
}
