"use client";

import { useEffect } from "react";

const DICTIONARY: Record<string, string> = {
  "Home": "होम", "About Us": "हमारे बारे में", "Modules": "मॉड्यूल", "Portals": "पोर्टल", "Teachers": "शिक्षक", "Notices": "सूचनाएँ", "Contact us": "संपर्क करें", "Portal login": "पोर्टल लॉगिन", "Register": "पंजीकरण", "Switch to dark mode": "डार्क मोड बदलें", "A smarter school operations platform": "स्कूल संचालन का बेहतर प्लेटफ़ॉर्म", "Every part of your school, working together.": "आपके स्कूल का हर हिस्सा, एक साथ काम करता है।", "Sign in to your portal": "अपने पोर्टल में लॉगिन करें", "Explore the platform": "प्लेटफ़ॉर्म देखें", "Latest updates": "नवीनतम अपडेट", "No public notices right now. Schools post holidays, events and circulars here.": "अभी कोई सार्वजनिक सूचना नहीं है। स्कूल यहाँ छुट्टियाँ, कार्यक्रम और परिपत्र प्रकाशित करते हैं।", "Our community at a glance.": "हमारे समुदाय की एक झलक", "The everyday work of a school, connected.": "स्कूल का रोज़मर्रा का काम, एक जगह जुड़े हुए।", "Everyone sees what they need. Nothing extra.": "हर व्यक्ति को वही दिखता है जिसकी जरूरत है।", "Frequently asked questions": "अक्सर पूछे जाने वाले प्रश्न", "Learn from teachers and mentors.": "शिक्षकों और मेंटर्स से सीखें", "Learn from people who have built the real thing.": "अनुभवी लोगों से सीखें", "Read full profile": "पूरा प्रोफ़ाइल पढ़ें", "Choose your portal": "अपना पोर्टल चुनें", "Open dashboard": "डैशबोर्ड खोलें", "Latest announcements": "नवीनतम घोषणाएँ", "Attendance": "उपस्थिति", "Dashboard": "डैशबोर्ड", "Logout": "लॉगआउट", "Workspace active": "वर्कस्पेस सक्रिय", "Student": "विद्यार्थी", "Teacher": "शिक्षक", "Parent": "अभिभावक", "School administrator": "स्कूल प्रशासक"
};

Object.assign(DICTIONARY, {
  "Communication Hub": "\u0938\u0902\u091a\u093e\u0930 \u0939\u092c",
  "Smart communication": "\u0938\u094d\u092e\u093e\u0930\u094d\u091f \u0938\u0902\u091a\u093e\u0930",
  "Your messages": "\u0906\u092a\u0915\u0947 \u0938\u0902\u0926\u0947\u0936",
  "Your announcements": "\u0906\u092a\u0915\u0940 \u0918\u094b\u0937\u0923\u093e\u090f\u0901",
  "No messages yet.": "\u0905\u092d\u0940 \u0915\u094b\u0908 \u0938\u0902\u0926\u0947\u0936 \u0928\u0939\u0940\u0902 \u0939\u0948।",
});

// A few older dictionary entries were committed after being decoded as UTF-8
// twice (for example "à¤¹à¥‹à¤®"). Repair them at runtime so existing builds
// continue to show readable Hindi while the catalog is migrated.
function repairMojibake(value: string) {
  if (!/[àÂÃ]/.test(value)) return value;
  try {
    const bytes = Array.from(value, (char) => `%${char.charCodeAt(0).toString(16).padStart(2, "0")}`).join("");
    return decodeURIComponent(bytes);
  } catch {
    return value;
  }
}
for (const key of Object.keys(DICTIONARY)) DICTIONARY[key] = repairMojibake(DICTIONARY[key]);

export default function HindiTranslationLayer() {
  useEffect(() => {
    const originals = new WeakMap<Text, string>();
    const translate = () => {
      const hindi = document.documentElement.lang === "hi";
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let node: Node | null;
      while ((node = walker.nextNode())) {
        const text = node as Text;
        const original = originals.get(text) ?? text.nodeValue ?? "";
        originals.set(text, original);
        const trimmed = original.trim();
        if (!trimmed || !DICTIONARY[trimmed]) continue;
        const translated = hindi ? original.replace(trimmed, DICTIONARY[trimmed]) : original;
        if (text.nodeValue !== translated) text.nodeValue = translated;
      }
    };
    translate();
    const observer = new MutationObserver(translate);
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    const onLanguage = () => translate();
    window.addEventListener("oshitech:language-change", onLanguage);
    return () => { observer.disconnect(); window.removeEventListener("oshitech:language-change", onLanguage); };
  }, []);
  return null;
}
