// Expo prebuild plugin. Trust this workstation's local development CA for
// localhost only, in Android debug variants only. Never ship it in main/release.
const { withDangerousMod } = require("expo/config-plugins");
const fs = require("node:fs");
const path = require("node:path");
const { X509Certificate } = require("node:crypto");

module.exports = function withMobileLocalHttps(config) {
  return withDangerousMod(config, ["android", async (mod) => {
    const cert = process.env.OSHITECH_LOCAL_CA || (process.env.LOCALAPPDATA &&
      path.join(process.env.LOCALAPPDATA, "Oshitech", "local-stack", "certs", "local-ca.pem"));
    if (!cert || !fs.existsSync(cert)) return mod;
    const ca = new X509Certificate(fs.readFileSync(cert));
    if (!ca.ca) throw new Error("Expected a local development CA certificate");
    for (const variant of ["debug", "debugOptimized"]) {
      const dir = path.join(mod.modRequest.platformProjectRoot, "app", "src", variant);
      const filename = path.join(dir, "AndroidManifest.xml");
      if (!fs.existsSync(filename)) continue;
      let manifest = fs.readFileSync(filename, "utf8");
      const ref = 'android:networkSecurityConfig="@xml/oshitech_local_network"';
      if (!manifest.includes(ref)) {
        if (manifest.includes("android:networkSecurityConfig=")) throw new Error("Existing Android debug network configuration");
        manifest = manifest.replace(/<application\b/, "<application " + ref);
        if (!manifest.includes(ref)) throw new Error("Android debug application tag missing");
        fs.writeFileSync(filename, manifest);
      }
      for (const folder of ["raw","xml"]) fs.mkdirSync(path.join(dir, "res", folder), {recursive:true});
      fs.writeFileSync(path.join(dir, "res/raw/oshitech_local_ca.pem"), ca.toString());
      fs.writeFileSync(path.join(dir, "res/xml/oshitech_local_network.xml"), [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<network-security-config>',
        '  <domain-config cleartextTrafficPermitted="true">',
        '    <domain includeSubdomains="false">localhost</domain>',
        '    <domain includeSubdomains="false">127.0.0.1</domain>',
        '    <trust-anchors><certificates src="@raw/oshitech_local_ca"/></trust-anchors>',
        '  </domain-config>',
        '</network-security-config>', ''
      ].join("\n"));
    }
    return mod;
  }]);
};
