from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from manga_sources import fetch

URL = "https://mangakatana.com/"


class Response(BytesIO):
    def geturl(self):
        return URL


class MangaTransport224(TestCase):
    @patch("manga_sources.time.sleep")
    @patch("manga_sources.build_opener")
    def test_retry_after(self, opener, sleep):
        run=opener.return_value.open
        run.side_effect=[HTTPError(URL,429,"",{"Retry-After":"45"},None),
                         HTTPError(URL,503,"",{"Retry-After":"later"},None),
                         Response(b"x"*131073)]
        self.assertEqual(len(fetch(URL, URL, True)),131073)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[30,2])
        self.assertEqual(run.call_args.args[0].get_header("Accept"),"image/*")
        self.assertEqual(run.call_args.kwargs["timeout"],20)

    @patch("manga_sources.time.sleep")
    @patch("manga_sources.build_opener")
    def test_stop_and_limits(self, opener, sleep):
        for code in [401,403,404]:
            opener.return_value.open.side_effect=HTTPError(URL,code,"",{},None)
            with self.assertRaises(RuntimeError):
                fetch(URL)
        sleep.assert_not_called()
        opener.return_value.open.side_effect=[Response(b"x"*(5*1024*1024+1))]
        with self.assertRaises(ValueError):
            fetch(URL)
        with self.assertRaises(ValueError):
            fetch(URL,"http://localhost/")

    @patch("manga_sources.time.sleep")
    @patch("manga_sources.build_opener")
    def test_network_failures_stop_at_three(self, opener, sleep):
        opener.return_value.open.side_effect=TimeoutError()
        with self.assertRaises(RuntimeError):
            fetch(URL)
        self.assertEqual(opener.return_value.open.call_count,3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[1,2])

