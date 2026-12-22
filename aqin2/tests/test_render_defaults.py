import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from aqin2.render_defaults import encoder_mode, incremental_enabled, signature_enabled
from aqin2.studio import js


class Defaults(unittest.TestCase):
    def test_host_scope_and_overrides(self):
        def browser_mode():
            return js("""import {launchRenderBrowser,localRenderDefaults} from './aqin2/core/render_browser.mjs';
                const gpu={auxAttributes:{glRenderer:'hardware'},
                    featureStatus:{'2d_canvas':'enabled',gpu_compositing:'enabled'}};
                const chromium={launch:async()=>({newBrowserCDPSession:async()=>({
                    send:async()=>({gpu}),detach:async()=>{}})})};
                const {graphics}=await launchRenderBrowser(chromium,{});
                console.log(JSON.stringify([graphics.mode,localRenderDefaults().signature??true]))""", {})
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
            for key in ("AQIN_GPU","AQIN_ENCODER","AQIN_INCREMENTAL"):
                os.environ.pop(key,None)
            self.assertEqual(browser_mode(),["gpu",True])
            self.assertTrue(signature_enabled({}))
            self.assertTrue(incremental_enabled())
            self.assertEqual(encoder_mode(),"auto")
            file=Path(tmp)/"Aqin"/"render-defaults.json"
            file.parent.mkdir()
            def write(host):
                data=dict(schema="aqin-render-defaults/1",hostname=host,signature=False,
                          gpu="off",encoder="cpu",incremental="off")
                file.write_text(json.dumps(data),encoding="utf-8-sig")
            write("other-"+socket.gethostname())
            self.assertEqual(browser_mode(),["gpu",True])
            self.assertTrue(signature_enabled({}))
            self.assertTrue(incremental_enabled())
            self.assertEqual(encoder_mode(),"auto")
            write(socket.gethostname())
            self.assertEqual(browser_mode(),["cpu",False])
            self.assertFalse(signature_enabled({}))
            self.assertFalse(incremental_enabled())
            self.assertEqual(encoder_mode(),"cpu")
            self.assertTrue(signature_enabled({"outputSignature":{"enabled":True}}))
            os.environ.update(AQIN_GPU="auto",AQIN_ENCODER="auto",AQIN_INCREMENTAL="auto")
            self.assertEqual(browser_mode(),["gpu",False])
            self.assertTrue(incremental_enabled())
            self.assertEqual(encoder_mode(),"auto")
