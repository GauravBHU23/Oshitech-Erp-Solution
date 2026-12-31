const SOCIAL_LINKS = [
  {
    name: "YouTube",
    href: "https://www.youtube.com/@oshitecherp?si=2NbR8cDwes31nt5E",
    color: "bg-red-50 text-red-600 [--social-night:#fca5a5]",
    path: (
      <path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2 31 31 0 0 0 0 12a31 31 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1A31 31 0 0 0 24 12a31 31 0 0 0-.5-5.8ZM9.6 15.5V8.5l6.3 3.5-6.3 3.5Z" />
    ),
  },
  {
    name: "Instagram",
    href: "https://www.instagram.com/oshitechofficial/",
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
    href: "https://x.com/oshitecherp",
    color: "bg-slate-100 text-slate-900 [--social-night:#f1f5f9]",
    path: (
      <path d="M18.3 2H21l-6.4 7.3L22.2 22h-6.6l-5.2-6.8L4.4 22H1.7l6.9-7.8L1 2h6.8l4.7 6.2Zm-1.2 18h1.8L7 3.9H5.1Z" />
    ),
  },
  {
    name: "Facebook",
    href: "https://www.facebook.com/profile.php?id=61598130697390",
    color: "bg-blue-50 text-blue-600 [--social-night:#93c5fd]",
    path: (
      <path d="M22 12a10 10 0 1 0-11.6 9.9v-7H7.9V12h2.5V9.8c0-2.5 1.5-3.9 3.8-3.9 1.1 0 2.2.2 2.2.2v2.4h-1.2c-1.2 0-1.6.8-1.6 1.6V12h2.8l-.4 2.9h-2.4v7A10 10 0 0 0 22 12Z" />
    ),
  },
  {
    name: "LinkedIn",
    href: "https://www.linkedin.com/in/oshitech-undefined-7b9865459/",
    color: "bg-sky-50 text-sky-700 [--social-night:#7dd3fc]",
    path: (
      <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28ZM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13ZM7.12 20.45H3.56V9h3.56v11.45ZM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0Z" />
    ),
  },
  {
    name: "WhatsApp",
    href: "https://chat.whatsapp.com/GWG4MDO63lnKl7I1diWZre?s=cl&p=a&iam=2",
    color: "bg-emerald-50 text-emerald-600 [--social-night:#6ee7b7]",
    path: (
      <path d="M12.04 2a9.94 9.94 0 0 0-8.46 15.16L2 22l4.98-1.52A9.94 9.94 0 1 0 12.04 2Zm0 18.14a8.2 8.2 0 0 1-4.18-1.14l-.3-.18-2.96.9.9-2.88-.2-.3a8.2 8.2 0 1 1 6.74 3.6Zm4.5-6.15c-.25-.12-1.46-.72-1.69-.8-.22-.08-.39-.12-.55.12-.17.25-.64.8-.78.97-.14.17-.29.19-.54.07-.25-.12-1.04-.38-1.98-1.22-.73-.65-1.23-1.46-1.37-1.71-.14-.25-.02-.38.11-.5.11-.11.25-.29.37-.43.12-.15.16-.25.25-.41.08-.17.04-.31-.02-.43-.06-.12-.55-1.33-.76-1.83-.2-.48-.4-.41-.55-.42h-.47c-.16 0-.43.06-.65.31-.23.25-.86.84-.86 2.05 0 1.21.88 2.38 1 2.55.13.16 1.74 2.66 4.22 3.73.59.25 1.05.41 1.4.52.59.19 1.13.16 1.56.1.48-.07 1.46-.6 1.67-1.18.2-.58.2-1.08.14-1.18-.06-.11-.22-.17-.47-.29Z" />
    ),
  },
];

export default function SocialIcons({ className = "" }: { className?: string }) {
  return (
    <ul className={`social-icons flex flex-wrap items-center gap-2 ${className}`}>
      {SOCIAL_LINKS.map((social) => (
        <li key={social.name} className="m-0 flex shrink-0 items-center">
          <a
            href={social.href}
            target="_blank"
            rel="noopener noreferrer"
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
