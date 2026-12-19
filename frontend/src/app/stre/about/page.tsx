import Image from "next/image";
import Link from "next/link";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";
import SchoolGallery from "@/components/SchoolGallery";
import styles from "@/components/About.module.css";

const distribution = [
  ["General knowledge", 40, "#5144ce"],
  ["Computer awareness", 15, "#008578"],
  ["Mathematics & science", 15, "#e99521"],
] as const;

const skills = [
  ["Technology & programming", "Python and Java, web and app development, database management (SQL), data structures and algorithms, AI fundamentals."],
  ["Data & business analytics", "Advanced MS Excel, data analytics, Power BI, business analytics and MIS reporting."],
  ["Digital & creative skills", "Digital marketing, social media marketing, Canva and graphic design, content creation, presentation skills and video editing."],
  ["Professional & accounting skills", "Tally with GST, office automation, short typing and stenography."],
  ["Technical & emerging technologies", "GIS and remote sensing, 3D modelling, AutoCAD fundamentals, digital electronics and robotics fundamentals."],
];

const links = [
  ["pattern", "Exam pattern"], ["dates", "Important dates"], ["awards", "Awards"],
  ["learning", "Free learning"], ["careers", "Internships"], ["gallery", "Gallery"],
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
      <nav aria-label="On this page" className="mx-auto flex max-w-6xl flex-wrap justify-center gap-x-6 gap-y-3 border-b border-[var(--edge)] px-4 py-5">
        {links.map(([id, label]) => <a key={id} className={styles.link} href={`#${id}`}>{label}</a>)}
      </nav>

      <section className={styles.section} id="pattern">
        <Heading label="Exam pattern">70 minutes · Online or offline</Heading>
        <div className="mt-6 grid gap-5 lg:grid-cols-2">
          <article className={styles.panel}>
            <h3>Section B · Classes 6–12</h3>
            <p>70 questions across three subject areas</p>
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
            <p>Opens<br /><strong>11 December 2026</strong></p>
            <p>Last day to register<br /><strong>26 January 2027</strong></p>
            <Link href="/stre" className={`mt-5 ${styles.link}`}>Registration form <Icon name="arrow" size={16} /></Link>
          </article>
          <article className={styles.panel}>
            <h3>Online exam</h3>
            <p>After registering, choose a date and time in the STRE portal when slots are announced. Check the portal and your registered email for confirmation and updates.</p>
            <Link href="/stre/candidate/login" className={`mt-5 ${styles.link}`}>Candidate portal <Icon name="arrow" size={16} /></Link>
          </article>
          <article className={styles.panel}>
            <h3>Offline exam</h3>
            <p>Participating schools can host the exam on campus in the last week of January, February or March 2027. Each school coordinates its date and time with the STRE team.</p>
          </article>
        </div>
      </section>

      <section className={styles.section} id="awards">
        <div className="grid items-center overflow-hidden rounded-3xl bg-[var(--lilac)] md:grid-cols-[2fr_3fr]">
          <Image src="/oshitech/gallery/g3-sports-day.svg" alt="Students on a winners’ podium" width={800} height={600} className="w-full" />
          <div className="p-6 sm:p-10">
            <Heading label="Awards & recognition">Up to ₹3 lakh in total prizes</Heading>
            <p className={styles.copy}>Class-wise awards include gold, silver and bronze medals, merit certificates for outstanding performers and special recognition for exceptional talent. Eligible participants receive participation certificates.</p>
          </div>
        </div>
      </section>

      <section className={styles.section} id="learning">
        <Heading label="Free learning">What can you learn after STRE?</Heading>
        <p className={styles.copy}>Training is available online and offline. Find the programme for your academic level.</p>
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
        <Heading label="Career opportunities">Internships and practical experience</Heading>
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
            <Link href="/stre/admit-card">Admit card</Link>
            <Link href="/stre/result">Results</Link>
          </div>
        </div>
      </section>
    </main>
    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </>;
}
