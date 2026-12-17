import { NextResponse } from "next/server";
import { LATEST_ANDROID_APK_URL } from "./apk-url";

export function GET() {
  return NextResponse.redirect(LATEST_ANDROID_APK_URL, 307);
}
