"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import Icon from "./Icon";
import styles from "./About.module.css";

const scenes = [
  ["g1-classroom", "Classroom", "A teacher explains a graph to students at their desks"],
  ["g2-computer-lab", "Computer lab", "Students work on charts at three computers"],
  ["g3-sports-day", "Sports day", "Students celebrate on the winners’ podium beside the track"],
  ["g4-annual-function", "Annual function", "Two students perform on stage in front of an audience"],
  ["g5-library", "Library", "A student reads between two colourful bookshelves"],
  ["g6-science-lab", "Science lab", "A teacher demonstrates an experiment with colourful liquids"],
  ["g7-exam-hall", "Exam hall", "Students sit an exam under a teacher’s supervision"],
  ["g8-group-photo", "Graduation", "Five students celebrate as graduation caps fly overhead"],
];

export default function SchoolGallery() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [index, setIndex] = useState(0);
  const [file, title, description] = scenes[index];
  const step = (offset: number) => setIndex(i => (i + offset + scenes.length) % scenes.length);

  return (
    <section className={styles.section} id="gallery" aria-labelledby="gallery-title">
      <p className={styles.kicker}>Gallery</p>
      <h2 id="gallery-title" className={styles.heading}>School life in illustrations</h2>
      <div className="mt-6 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
        {scenes.map(([name, label], i) => (
          <button key={name} type="button" aria-haspopup="dialog" aria-label={`Enlarge ${label}`}
            className={styles.tile} onClick={() => { setIndex(i); dialog.current?.showModal(); }}>
            <Image src={`/oshitech/gallery/${name}.svg`} width={800} height={600} alt="" />
            <span className="flex items-center justify-between gap-1 p-3 text-xs font-semibold sm:p-4 sm:text-sm">{label}<Icon name="external" size={15} /></span>
          </button>
        ))}
      </div>
      <dialog ref={dialog} aria-labelledby="scene-label" className={styles.viewer}
        onClick={e => { if (e.target === e.currentTarget) e.currentTarget.close(); }}
        onKeyDown={e => {
          if (e.key === "ArrowLeft") step(-1);
          if (e.key === "ArrowRight") step(1);
        }}>
        <div>
          <div className="flex items-center justify-between gap-3 px-4 py-2">
            <h3 id="scene-label" aria-live="polite" className="font-semibold">{title} · {index + 1} / {scenes.length}</h3>
            <button type="button" aria-label="Close gallery" onClick={() => dialog.current?.close()}><Icon name="close" /></button>
          </div>
          <Image src={`/oshitech/gallery/${file}.svg`} alt={description} width={800} height={600} className="max-h-[62dvh] w-full object-contain" />
          <div className="flex justify-between px-4 py-2 text-sm">
            <button type="button" onClick={() => step(-1)}><Icon name="arrow" className="rotate-180" /> Previous</button>
            <button type="button" onClick={() => step(1)}>Next <Icon name="arrow" /></button>
          </div>
        </div>
      </dialog>
    </section>
  );
}
