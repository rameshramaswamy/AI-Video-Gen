import React from "react";

export default function Timeline({ shots }) {
  if (!shots || shots.length === 0)
    return <div className="p-4 text-gray-400">Waiting for AI...</div>;

  return (
    <div className="flex overflow-x-auto gap-4 p-6 bg-gray-900 rounded-lg min-h-[200px]">
      {shots.map((shot) => (
        <div key={shot.shot_id} className="min-w-[200px] flex flex-col gap-2">
          {/* Video Player */}
          <div className="relative aspect-video bg-black rounded border border-gray-700 overflow-hidden">
            <video src={shot.video_url} controls className="w-full h-full" />
            <span className="absolute top-1 right-1 bg-green-500 text-xs px-1 rounded">
              {shot.duration}s
            </span>
          </div>

          {/* Metadata */}
          <div className="text-xs text-gray-300 font-mono line-clamp-2">
            {shot.prompt}
          </div>
        </div>
      ))}
    </div>
  );
}
