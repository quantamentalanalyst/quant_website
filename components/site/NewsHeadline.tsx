"use client";
import { useState } from "react";
import ImagePopup from "./ImagePopup";

// One news headline. When the item carries an image, clicking the headline
// raises the Image Popup over this page, and the popup carries the article
// link (opening it directly would cover the photo with a new tab). Items
// without an image are a plain link; items with neither are plain text.
export default function NewsHeadline({
  headline,
  href,
  image,
  venue,
}: {
  headline: string;
  href?: string;
  image?: string;
  venue?: string;
}) {
  const [open, setOpen] = useState(false);

  const label = image ? (
    <span className="inline-flex items-baseline gap-1.5">
      <span>{headline}</span>
      {/* affordance: this headline also has a photo behind it */}
      <span className="text-[10px] text-text-faint" aria-hidden="true">
        [img]
      </span>
    </span>
  ) : (
    headline
  );

  return (
    <>
      {image ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="cursor-pointer text-left text-link no-underline hover:opacity-80"
        >
          {label}
        </button>
      ) : href ? (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="text-link no-underline hover:opacity-80"
        >
          {label}
        </a>
      ) : (
        <span className="text-text">{headline}</span>
      )}

      {open && image && (
        <ImagePopup
          src={image}
          caption={headline}
          credit={venue}
          href={href}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}
