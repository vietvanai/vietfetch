#!/bin/bash
# Build a local-only FFmpeg from the checkout pinned in native-preview.yml.
set -euo pipefail
cd "$(dirname "$0")/../ffmpeg-source"
./configure --disable-autodetect --disable-network --disable-x86asm --disable-doc \
  --disable-debug --disable-shared --enable-static --disable-ffplay --disable-ffprobe \
  --disable-everything --enable-ffmpeg --enable-indev=lavfi --enable-protocol=file,pipe \
  --enable-demuxer=mov,matroska,mpegts,aac --enable-muxer=mp4,mov,null,adts,ipod \
  --enable-bsf=aac_adtstoasc,extract_extradata,h264_mp4toannexb,hevc_mp4toannexb,vp9_superframe \
  --enable-decoder=aac,mp3,opus,vorbis,flac,h264,hevc,av1,vp9,vp8,mpeg4,wrapped_avframe,pcm_s16le,pcm_f64le,pcm_u8 \
  --enable-parser=aac,h264,hevc,av1,vp9,opus,mpeg4video,mpegaudio \
  --enable-filter=color,anullsrc,testsrc2,scale,aresample,format,aformat,anull,null,trim,atrim,apad \
  --enable-encoder=mpeg4,wrapped_avframe,pcm_s16le,aac
make -j"$(sysctl -n hw.ncpu)" ffmpeg > ../ffmpeg-build.log
./ffmpeg -version
