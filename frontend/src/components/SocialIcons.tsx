// Placeholder hrefs ("#") — replace with the school's real social profile URLs when available.
const SOCIAL_LINKS = [
  {
    name: "YouTube",
    href: "#",
    color: "bg-red-50 text-red-600 [--social-night:#fca5a5]",
    path: (
      <path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2 31 31 0 0 0 0 12a31 31 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1A31 31 0 0 0 24 12a31 31 0 0 0-.5-5.8ZM9.6 15.5V8.5l6.3 3.5-6.3 3.5Z" />
    ),
  },
  {
    name: "Instagram",
    href: "#",
    color: "bg-fuchsia-50 text-fuchsia-600 [--social-night:#f0abfc]",
    path: (
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M2 7.5A5.5 5.5 0 0 1 7.5 2h9A5.5 5.5 0 0 1 22 7.5v9a5.5 5.5 0 0 1-5.5 5.5h-9A5.5 5.5 0 0 1 2 16.5ZM12 7.7a4.3 4.3 0 1 0 0 8.6 4.3 4.3 0 0 0 0-8.6Zm0 1.7a2.6 2.6 0 1 1 0 5.2 2.6 2.6 0 0 1 0-5.2Zm4.4-3a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"
      />
    ),
  },
  {
    name: "Twitter / X",
    href: "#",
    color: "bg-slate-100 text-slate-900 [--social-night:#f1f5f9]",
    path: (
      <path d="M18.3 2H21l-6.4 7.3L22.2 22h-6.6l-5.2-6.8L4.4 22H1.7l6.9-7.8L1 2h6.8l4.7 6.2Zm-1.2 18h1.8L7 3.9H5.1Z" />
    ),
  },
  {
    name: "Facebook",
    href: "#",
    color: "bg-blue-50 text-blue-600 [--social-night:#93c5fd]",
    path: (
      <path d="M22 12a10 10 0 1 0-11.6 9.9v-7H7.9V12h2.5V9.8c0-2.5 1.5-3.9 3.8-3.9 1.1 0 2.2.2 2.2.2v2.4h-1.2c-1.2 0-1.6.8-1.6 1.6V12h2.8l-.4 2.9h-2.4v7A10 10 0 0 0 22 12Z" />
    ),
  },
];

export default function SocialIcons({ className = "" }: { className?: string }) {
  return (
    <ul className={`social-icons flex items-center gap-2 ${className}`}>
      {SOCIAL_LINKS.map((social) => (
        <li key={social.name} className="m-0 flex shrink-0 items-center">
          <a
            href={social.href}
            target="_blank"
            rel="noreferrer"
            aria-label={social.name}
            title={social.name}
            className={`social-icon grid h-9 w-9 place-items-center rounded-full border border-current/15 transition hover:shadow-sm motion-safe:hover:-translate-y-0.5 ${social.color}`}
          >
            <svg aria-hidden="true" width={17} height={17} viewBox="0 0 24 24" fill="currentColor">{social.path}</svg>
          </a>
        </li>
      ))}
    </ul>
  );
}
