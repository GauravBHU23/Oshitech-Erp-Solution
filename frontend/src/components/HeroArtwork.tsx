import Image from "next/image";

export default function HeroArtwork({ file }: { file: string }) {
  return <div aria-hidden="true" className="hero-artwork pointer-events-none">
    <Image unoptimized src={`/oshitech/${file}.svg`} alt="" width={640} height={420} className="h-full w-full object-contain" />
  </div>;
}
