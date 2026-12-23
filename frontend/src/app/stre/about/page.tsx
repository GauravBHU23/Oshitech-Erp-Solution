import Image from "next/image";
import Link from "next/link";
import StreGatedLink from "@/components/StreGatedLink";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";
import SchoolGallery from "@/components/SchoolGallery";
import styles from "@/components/About.module.css";
import { oshitechSkills as skills } from "@/lib/oshitechAreas";

const distribution = [
  ["General knowledge", 40, "#5144ce"],
  ["Computer awareness", 15, "#008578"],
  ["Mathematics & science", 15, "#e99521"],
] as const;


const links = [
  ["pattern", "Exam pattern", "layers"], ["dates", "Important dates", "calendar"], ["awards", "Awards", "award"],
  ["learning", "Free learning", "book"], ["careers", "Internships", "idcard"], ["gallery", "Gallery", "eye"],
];

function Heading({ label, children }: { label: string; children: string }) {
  return <><p className={styles.kicker}>{label}</p><h2 className={styles.heading}>{children}</h2></>;
}

export default function AboutStrePage() {
  return <>
    <SiteHeader />
    <main className={styles.page}>
      <div className={styles.band}>
        <section className={styles.hero}>
          <div>
            <p className={styles.kicker}>STRE · Students Talent Recognition Exam</p>
            <h1>Discover talent. <span>Unlock potential.</span> Build the future.</h1>
            <p className={styles.copy}>STRE helps students in rural and urban communities discover their strengths. Students from Class 3 through postgraduation can compete at their own level and explore programming, innovation and entrepreneurship.</p>
            <div className={styles.actions}>
              <Link href="/stre">Register for STRE <Icon name="arrow" size={16} /></Link>
              <Link href="/stre/status">Check status</Link>
            </div>
            <p className="mt-6 max-w-lg text-xs leading-5 text-[var(--muted)]">An initiative by Oshitech under the aegis of Atal Incubation Centre, Banaras Hindu University (AIC-BHU), Varanasi.</p>
          </div>
          <Image priority src="/oshitech/04-role-stre-exam.svg" width={800} height={600} alt="Student with a medal, certificate and trophy" />
        </section>
      </div>
      <nav aria-label="On this page" className="stre-about-nav sticky top-[68px] z-30 border-b border-slate-200/80 bg-white/85 px-4 py-3 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl gap-2 overflow-x-auto sm:flex-wrap sm:justify-center [scrollbar-width:none]">
          {links.map(([id, label, icon]) => <a key={id} href={`#${id}`} className="inline-flex shrink-0 items-center gap-2 rounded-full border border-indigo-100 bg-white px-4 py-2 text-sm font-semibold text-slate-700 shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 hover:shadow-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500"><span className="grid h-6 w-6 place-items-center rounded-full bg-indigo-50 text-indigo-600"><Icon name={icon} size={13} /></span>{label}</a>)}
        </div>
      </nav>

      <section className={styles.section} id="pattern">
        <Heading label="Exam pattern">70 minutes · Online or offline</Heading>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[["Section A", "Classes 3–5"], ["Section B", "Classes 6–12"], ["Section C", "Graduation"], ["Section D", "Postgraduation"]].map(([section, level]) => <article key={section} className={styles.panel}><h3>{section}</h3><p>{level}</p></article>)}
        </div>
        <div className="mt-6 grid gap-5 lg:grid-cols-2">
          <article className={styles.panel}>
            <h3>Section B · Classes 6–12</h3>
            <p>20 class-matched questions across mathematics, science, English, and general knowledge</p>
            <div className="my-5 flex h-3 gap-1 overflow-hidden rounded-full" aria-hidden="true">
              {distribution.map(([name, count, color]) => <span key={name} style={{ flex: count, background: color }} />)}
            </div>
            <dl className="grid gap-3 text-sm">
              {distribution.map(([name, count, color]) => (
                <div key={name} className="flex items-center justify-between gap-3">
                  <dt className="flex items-center gap-2"><span className="h-3 w-3 shrink-0 rounded-full" style={{ background: color }} />{name}</dt>
                  <dd className="font-bold tabular-nums">{count}</dd>
                </div>
              ))}
            </dl>
            <p>Mathematics and science questions follow the syllabus for your class.</p>
          </article>
          <article className={styles.panel}>
            <Image src="/oshitech/06-icon-stre-trophy.svg" width={50} height={50} alt="" className="mb-4" />
            <h3>Who do you compete with?</h3>
            <p>Each class or academic category has its own assessment, rankings and merit list. For example, Class 8 students compete only with other Class 8 students.</p>
            <p>Your performance within your group and the published selection criteria determine your eligibility for awards.</p>
          </article>
        </div>
      </section>

      <section className={styles.section} id="dates">
        <Heading label="Important dates">Registration and exam schedule</Heading>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          <article className={styles.panel}>
            <h3>Registration window</h3>
            <p>Opens<br /><strong>31 January 2026</strong></p>
            <p>Last day to register<br /><strong>26 January 2027</strong></p>
            <Link href="/stre" className={`mt-5 ${styles.link}`}>Registration form <Icon name="arrow" size={16} /></Link>
          </article>
          <article className={styles.panel}>
            <h3>Online exam</h3>
            <p>After registering, choose a date and time in the STRE portal when slots are announced. Check the portal and your registered email for confirmation and updates.</p>
            <StreGatedLink href="/stre/candidate/login" className={`mt-5 ${styles.link}`}>Candidate portal <Icon name="arrow" size={16} /></StreGatedLink>
          </article>
          <article className={styles.panel}>
            <h3>Offline exam</h3>
            <p>Participating schools can host the exam on campus in the last week of January, February or March 2027. Each school coordinates its date and time with the STRE team.</p>
          </article>
        </div>
      </section>

      <section className={styles.section} id="awards">
        <div className="grid items-center overflow-hidden rounded-3xl bg-[var(--lilac)] md:grid-cols-[2fr_3fr]">
          <Image src="/oshitech/54-stre-awards-recognition.svg" alt="Trophy, medals and certificates for STRE winners" width={640} height={440} className="w-full" />
          <div className="p-6 sm:p-10">
            <Heading label="Awards & recognition">Up to ₹3 lakh in total prizes</Heading>
            <p className={styles.copy}>Class-wise awards include gold, silver and bronze medals, merit certificates for outstanding performers and special recognition for exceptional talent. Eligible participants receive participation certificates.</p>
          </div>
        </div>
      </section>

      <section className={styles.section} id="learning">
        <div className="flex items-center justify-between gap-6"><div><Heading label="Free learning">What can you learn after STRE?</Heading>
        <p className={styles.copy}>Training is available online and offline. Find the programme for your academic level.</p></div>
        <Image src="/oshitech/55-stre-free-learning.svg" alt="" aria-hidden="true" width={640} height={440} className="hidden h-40 w-auto shrink-0 md:block" /></div>
        <div className="mt-6 grid gap-5 md:grid-cols-2">
          <article className={styles.panel}>
            <h3>Section A · Classes 3–5</h3>
            <p><strong>Six months of free learning</strong></p>
            <p>Build simple games in Scratch, explore robotics and practise creative and logical thinking.</p>
          </article>
          <article className={styles.panel}>
            <h3>Section B · Classes 6–12</h3>
            <p><strong>Six months of free training with experts</strong></p>
            <p>Learn Python, Java, website and app development, game development, social media and digital marketing. Take part in hackathons and innovation activities.</p>
          </article>
          <article className={`${styles.panel} md:col-span-2`}>
            <h3>Sections C & D · Graduation and postgraduation</h3>
            <p>Choose any four skills free through the Oshitech Learning Portal. Expand a category to see your options.</p>
            {skills.map(([title, items]) => <details key={title}><summary>{title}</summary><p>{items}</p></details>)}
          </article>
        </div>
      </section>

      <section className={styles.section} id="careers">
        <div className="flex items-center justify-between gap-6"><Heading label="Career opportunities">Internships and practical experience</Heading>
        <Image src="/oshitech/56-stre-internship-career.svg" alt="" aria-hidden="true" width={640} height={440} className="hidden h-40 w-auto shrink-0 md:block" /></div>
        <div className="mt-6 grid gap-5 md:grid-cols-2">
          <article className={styles.panel}>
            <h3>Sections C & D · ₹2,000 per month for six months</h3>
            <p>Only selected undergraduate and postgraduate students can receive a paid internship. Selection depends on eligibility, performance and available positions.</p>
            <ul>
              <li>Work on industry projects, research and documentation.</li>
              <li>Join hackathons, coding contests and innovation challenges.</li>
              <li>Get mentoring, résumé feedback and interview practice.</li>
              <li>Develop a startup idea and explore employment, freelancing and self-employment.</li>
            </ul>
          </article>
          <article className={styles.panel}>
            <h3>Additional STRE benefits</h3>
            <ul>
              <li>Free AcademIQ.ai services for the top 20 students.</li>
              <li>Visits to the AIC-BHU innovation ecosystem.</li>
              <li>Technology and entrepreneurship workshops.</li>
              <li>Opportunities to present original ideas and projects.</li>
              <li>Continued learning through Oshitech.</li>
            </ul>
          </article>
        </div>
      </section>
      <SchoolGallery />
      <section className={styles.section}>
        <div className={styles.panel}>
          <Heading label="Our vision">Your talent. Your recognition. Your future.</Heading>
          <p className={styles.copy}>We want every student to discover what they do well, practise those skills and turn an idea into a project or a career.</p>
          <div className={styles.actions}>
            <Link href="/stre">Register for STRE <Icon name="arrow" size={16} /></Link>
            <Link href="/stre/status">Check status</Link>
            <StreGatedLink href="/stre/admit-card">Admit card</StreGatedLink>
            <StreGatedLink href="/stre/result">Results</StreGatedLink>
          </div>
        </div>
      </section>
    </main>
    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </>;
}
