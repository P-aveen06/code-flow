export interface GuideImage {
  src: string;
  alt: string;
  width: number;
  height: number;
}

export function FlagsmithImage({ src, alt, width, height }: GuideImage) {
  return (
    <a href={src} target="_blank" rel="noreferrer" className="flagsmith-doc__image" aria-label={`${alt}. Open full-size image in a new tab.`}>
      <img src={src} alt={alt} width={width} height={height} loading="lazy" />
    </a>
  );
}
