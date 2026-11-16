import { ArrowRight } from "lucide-react";
import Image from "next/image";
import { profile } from "@/data/profile";
import { ButtonLink } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { CvAction } from "@/components/ui/CvAction";
import { TechIcon } from "@/components/ui/TechIcon";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";

/** Rounded tile grid behind the portrait (decorative). */
function TileGrid() {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute -inset-x-4 inset-y-0 grid grid-cols-7 content-center gap-1.5 [mask-image:radial-gradient(60%_58%_at_50%_45%,#000_35%,transparent_100%)] sm:gap-2 lg:-right-16 lg:left-0 xl:grid-cols-8"
    >
      {Array.from({ length: 72 }, (_, i) => (
        <span
          key={i}
          className="aspect-square rounded-xl border border-foreground/[0.11] bg-foreground/[0.02] max-xl:[&:nth-child(n+64)]:hidden"
        />
      ))}
    </div>
  );
}

export function HeroSection() {
  const { name, role, intro, portrait, heroStack } = profile;
  const [firstName, ...rest] = name.split(" ");
  const lastName = rest.join(" ");

  return (
    <section
      id="home"
      aria-labelledby="home-heading"
      className="anchor-offset hero-backdrop relative flex min-h-svh flex-col overflow-hidden pt-(--nav-height)"
    >
      <Container className="grid flex-1 items-center gap-10 pt-10 lg:grid-cols-12 lg:gap-6 lg:pt-6">
        {/* Copy */}
        <Stagger trigger="mount" stagger={0.12} delay={0.1} className="relative z-10 order-2 lg:order-1 lg:col-span-6 lg:py-16">
          <StaggerItem
            as="p"
            variant="left"
            className="flex items-center gap-5 text-sm font-medium uppercase tracking-[0.2em] text-foreground"
          >
            <span aria-hidden className="h-[3px] w-12 rounded-full bg-accent" />
            {name}
          </StaggerItem>

          <StaggerItem>
          <h1 id="home-heading" className="mt-7">
            <span className="block text-[clamp(2.75rem,1.6rem+4.4vw,5rem)] font-bold leading-[1.02] tracking-[-0.03em] text-foreground">
              {firstName} <span className="text-gradient-accent">{lastName}</span>
            </span>
            <span className="mt-2 block text-[clamp(2rem,1.3rem+2.9vw,3.6rem)] font-normal leading-[1.08] tracking-[-0.02em] text-foreground">
              {role}
            </span>
          </h1>
          </StaggerItem>

          <StaggerItem as="p" className="mt-7 max-w-[34rem] text-lead text-foreground/75">
            {intro}
          </StaggerItem>

          <StaggerItem className="mt-10 flex flex-wrap items-center gap-4">
            <ButtonLink href="#projects" size="lg" className="h-14 px-8">
              Explore Projects
              <ArrowRight aria-hidden className="size-4" />
            </ButtonLink>
            <CvAction size="lg" className="h-14 px-7" />
          </StaggerItem>
        </Stagger>

        {/* Portrait */}
        <div className="relative order-1 mx-auto w-full max-w-md self-stretch sm:max-w-lg lg:order-2 lg:col-span-6 lg:-mr-6 lg:flex lg:max-w-none lg:items-end lg:justify-center">
          <TileGrid />
          {portrait && (
            <Image
              src={portrait.src}
              alt={portrait.alt}
              width={portrait.width}
              height={portrait.height}
              preload
              loading="eager"
              sizes="(min-width: 1024px) 46vw, (min-width: 640px) 32rem, 100vw"
              className="portrait-mask relative mx-auto h-auto w-full animate-fade-up mix-blend-lighten lg:max-h-[calc(100svh-var(--nav-height)-8rem)] lg:w-auto"
              style={{ animationDelay: "200ms" }}
            />
          )}
        </div>
      </Container>

      {/* Tech strip */}
      <Container className="relative z-10 pb-10 pt-6 lg:pb-12">
        <Stagger
          as="ul"
          trigger="mount"
          stagger={0.07}
          delay={0.7}
          aria-label="Core tools"
          className="grid grid-cols-4 gap-y-8 sm:grid-cols-8 sm:gap-y-0 sm:divide-x sm:divide-foreground/15"
        >
          {heroStack.map((tech) => (
            <StaggerItem as="li" variant="scale" hover key={tech.id} className="flex justify-center">
              <span
                title={tech.label}
                className="text-foreground/70 transition-colors duration-200 hover:text-foreground"
              >
                <TechIcon id={tech.id} className="h-8 w-auto sm:h-9 lg:h-10" />
                <span className="sr-only">{tech.label}</span>
              </span>
            </StaggerItem>
          ))}
        </Stagger>
      </Container>
    </section>
  );
}
