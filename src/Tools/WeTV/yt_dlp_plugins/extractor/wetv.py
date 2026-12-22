from yt_dlp.extractor.tencent import WeTvEpisodeIE

class WeTvCurrentIE(WeTvEpisodeIE, plugin_name="sd_wetv"):
    # The App Router no longer embeds __NEXT_DATA__. OG tags provide the title.
    def _get_webpage_metadata(self, webpage, video_id):
        if "__NEXT_DATA__" in webpage:
            return super()._get_webpage_metadata(webpage, video_id)
        return {}
