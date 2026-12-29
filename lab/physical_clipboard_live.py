"""Guest-only: prove history exclusion with an unprotected synthetic control."""
import asyncio
import json
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

async def main():
    if os.environ.get('TERPPILOT_DISPOSABLE_INPUT') != 'yes':
        raise SystemExit('Only on a disposable Windows guest')
    import borrow
    from winrt.windows.applicationmodel.datatransfer import Clipboard, DataPackage
    enabled=Clipboard.is_history_enabled()
    if not enabled:
        print(json.dumps(dict(history_enabled=False,result='UNVERIFIED: clipboard history is disabled on this guest')))
        return 2
    public='TerpPilot history control '+uuid.uuid4().hex
    private='TerpPilot protected synthetic text '+uuid.uuid4().hex
    async def contains(text):
        result=await Clipboard.get_history_items_async()
        for item in result.items:
            if item.content.contains('Text') and await item.content.get_text_async()==text:
                return True
        return False
    data=DataPackage()
    data.set_text(public)
    Clipboard.set_content(data)
    await asyncio.sleep(.5)
    control=await contains(public)
    with borrow.Clip() as clip:
        clip.put(private)
        await asyncio.sleep(.5)
        leaked=await contains(private)
    print(json.dumps(dict(history_enabled=True,unprotected_control_recorded=control,protected_text_recorded=leaked)))
    return int(not control or leaked)

if __name__=='__main__':sys.exit(asyncio.run(main()))
