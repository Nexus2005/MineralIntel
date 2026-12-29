"use client";

import { useSiteContent } from "@/components/cms/useSiteContent";
import { imageOf, resolveImage, textOf } from "@/lib/site-content";

/**
 * Left water panel — exact replica of login.html (same classes, same layout).
 * Every text + popup image is a CMS slot (login.water), editable from /admin.
 */
export function LoginWaterPanel() {
  const cms = useSiteContent(["login.water"]);
  const t = (key: string, fallback: string) =>
    textOf(cms, "login.water", key, fallback);
  const img = (key: string, fallback: string) =>
    resolveImage(imageOf(cms, "login.water", key, fallback));

  const pop = (
    imgKey: string,
    fallbackImg: string,
    bKey: string,
    fallbackB: string,
    smallKey: string,
    fallbackSmall: string,
    upKey?: string,
  ) => {
    const up = upKey ? t(upKey, "") : "";
    return (
      <>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={img(imgKey, fallbackImg)} alt="" />
        <span>
          <b>{t(bKey, fallbackB)}</b>
          {up && (
            <>
              {" "}<span className="up">{up}</span>
            </>
          )}
          <br />
          <small>{t(smallKey, fallbackSmall)}</small>
        </span>
      </>
    );
  };

  return (
    <div className="water-col" id="mi-waterHost">
      <canvas id="mi-water" />
      <div className="water-inner">
        <span className="eyebrow">
          {t("eyebrow", "MINERAL INTELLIGENCE PLATFORM")}
        </span>
        <h1
          dangerouslySetInnerHTML={{
            __html: t(
              "heading_html",
              "Research deeper. <span>Connect the evidence.</span>",
            ),
          }}
        />
        <p>
          {t(
            "body",
            "Access your MineralIntel workspace to explore evidence, research and connected intelligence.",
          )}
        </p>
        <div
          className="script"
          dangerouslySetInnerHTML={{
            __html: t("sign_html", "New to MineralIntel? <span>Explore the platform.</span>"),
          }}
        />
        <p className="quote">
          &ldquo;{t("quote", "Every insight should lead back to evidence.")}&rdquo;
        </p>
      </div>
      <div className="pop pop1">
        {pop(
          "pop1_img",
          "/landing/telegram-communication-chat-interaction-network-connection-svgrepo-com.svg",
          "pop1_b",
          "Research Papers",
          "pop1_small",
          "Scientific literature",
          "pop1_up",
        )}
      </div>
      <div className="pop pop2">
        {pop(
          "pop2_img",
          "/landing/instagram-1-svgrepo-com.svg",
          "pop2_b",
          "Indian Patents",
          "pop2_small",
          "Patent intelligence",
        )}
      </div>
      <div className="pop pop3">
        {pop(
          "pop3_img",
          "/landing/google-authenticator-2-logo-svgrepo-com.svg",
          "pop3_b",
          "Technologies",
          "pop3_small",
          "Connected technical knowledge",
        )}
      </div>
    </div>
  );
}
