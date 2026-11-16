import Image from "next/image";
import type { Article } from "@/types/content";
import { categoryMeta } from "@/data/articles";
import { LinkedInIcon, MediumIcon } from "@/components/ui/BrandIcons";
import { cn } from "@/lib/utils";

/**
 * Cover artwork. Uses the article's own image when set; otherwise a generated
 * editorial cover tinted by category. Zooms gently when the parent `group` is hovered.
 */
export function ArticleCover({ article, sizes, className }: { article: Article; sizes: string; className?: string }) {
  const color = categoryMeta[article.category].color;
  const Glyph = article.platform === "medium" ? MediumIcon : LinkedInIcon;
  const zoom = "transition-transform duration-[900ms] ease-[cubic-bezier(0.22,1,0.36,1)] group-hover:scale-[1.06]";

  return (
    <div className={cn("relative overflow-hidden bg-background-secondary", className)}>
      {article.coverImage ? (
        <>
          <Image
            src={article.coverImage.src}
            alt={article.coverImage.alt}
            fill
            sizes={sizes}
            unoptimized={/^https?:/.test(article.coverImage.src)}
            className={cn("object-cover", zoom)}
          />
          <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-background/60 via-transparent to-transparent" />
        </>
      ) : (
        <div aria-hidden className={cn("absolute inset-0", zoom)}>
          <div
            className="absolute inset-0 opacity-90 transition-opacity duration-700 group-hover:opacity-100"
            style={{
              background: `radial-gradient(120% 90% at 85% 10%, color-mix(in srgb, ${color} 38%, transparent), transparent 60%), radial-gradient(90% 80% at 0% 100%, color-mix(in srgb, var(--accent) 22%, transparent), transparent 65%)`,
            }}
          />
          <div className="bg-grid absolute inset-0 opacity-40 [mask-image:linear-gradient(to_bottom,black,transparent)]" />
          {/* Ruled "manuscript" lines */}
          <div className="absolute inset-x-[12%] bottom-[18%] space-y-2.5 opacity-40">
            <div className="h-px w-3/4 bg-foreground/50" />
            <div className="h-px w-full bg-foreground/30" />
            <div className="h-px w-2/3 bg-foreground/20" />
          </div>
          <Glyph className="absolute right-[8%] top-[12%] size-[22%] max-h-16 max-w-16 text-foreground/15" />
        </div>
      )}
    </div>
  );
}
