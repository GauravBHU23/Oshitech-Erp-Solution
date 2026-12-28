import Icon from "@/components/Icon";

// Real, zoomable Google Map of the Oshitech office (AIC BHU, Banaras Hindu University).
const OFFICE = "AIC BHU, Banaras Hindu University, Varanasi, Uttar Pradesh 221005";
const query = encodeURIComponent(OFFICE);

export default function CampusMap() {
  return (
    <section aria-label="Office location" className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-lg shadow-slate-900/5">
      <iframe
        title="Map: Oshitech office at AIC BHU, Varanasi"
        src={`https://www.google.com/maps?q=${query}&z=16&output=embed`}
        className="block h-[300px] w-full border-0 sm:h-[340px]"
        loading="lazy"
        referrerPolicy="no-referrer-when-downgrade"
        allowFullScreen
      />
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 p-4">
        <div>
          <h2 className="text-sm font-bold text-slate-900">Oshitech office</h2>
          <p className="mt-1 text-xs text-slate-600">5th Floor, AIC BHU, Varanasi, Uttar Pradesh 221005</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href={`https://www.google.com/maps/search/?api=1&query=${query}`} target="_blank" rel="noreferrer" className="btn-ghost !px-4 !py-2.5 text-xs">Open in Maps</a>
          <a href={`https://www.google.com/maps/dir/?api=1&destination=${query}`} target="_blank" rel="noreferrer" className="btn-primary !px-4 !py-2.5 text-xs">
            Get directions <Icon name="arrow" size={15} className="-rotate-45" />
          </a>
        </div>
      </div>
    </section>
  );
}
