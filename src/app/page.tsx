import { HeroSection } from "@/components/sections/HeroSection";
import { AboutSection } from "@/components/sections/AboutSection";
import { EducationSection } from "@/components/sections/EducationSection";
import { ExpertiseSection } from "@/components/sections/ExpertiseSection";
import { ProjectsSection } from "@/components/sections/ProjectsSection";
import { ExperienceSection } from "@/components/sections/ExperienceSection";
import { ResearchSection } from "@/components/sections/ResearchSection";
import { ResearchInterestsSection } from "@/components/sections/ResearchInterestsSection";
import { WritingSection } from "@/components/sections/WritingSection";
import { ActivitySection } from "@/components/sections/ActivitySection";
import { BuildingSection } from "@/components/sections/BuildingSection";
import { ContactSection } from "@/components/sections/ContactSection";
import { SectionScroller } from "@/components/effects/SectionScroller";

/** Homepage — sections in their required order. */
export default function HomePage() {
  return (
    <>
      <SectionScroller />
      <HeroSection />
      <AboutSection />
      <EducationSection />
      <ExpertiseSection />
      <ProjectsSection />
      <ExperienceSection />
      <ResearchSection />
      <ResearchInterestsSection />
      <WritingSection />
      <ActivitySection />
      <BuildingSection />
      <ContactSection />
    </>
  );
}
