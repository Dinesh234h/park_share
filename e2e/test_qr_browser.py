"""Real browser decoding from a QR image and Chromium's simulated camera file.

Run against a fresh disposable demo database seeded just before startup.
The camera is a generated video file, not a person's webcam.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os

from PIL import Image
from playwright.sync_api import sync_playwright, expect

URL=os.getenv("PARKSHARE_URL","http://127.0.0.1:8000")
CHROME=os.getenv("CHROMIUM","/usr/bin/chromium")
BASE_ARGS=["--no-sandbox"]


def login(page,role):
    page.goto(URL)
    page.get_by_role("button",name=role,exact=True).click()
    expect(page.get_by_role("link",name="Overview")).to_be_visible()


def preserve_pass(page,path):
    # Capture the real server-generated image at its integral QR module size.
    img=page.get_by_alt_text("QR access code").first
    expect(img).to_be_visible()
    img.evaluate("el=>{el.style.width=el.naturalWidth+'px';el.style.height=el.naturalHeight+'px'}")
    img.screenshot(path=str(path))


def video_file(image_path,path):
    # Fake camera: 640x480, 10fps, 4:2:0 monochrome frames.
    # No ffmpeg, external capture or physical devices required.
    with Image.open(image_path) as source:
        qr=source.convert("L").resize((340,340),Image.Resampling.NEAREST)
        frame=Image.new("L",(640,480),255)
        frame.paste(qr,((640-340)//2,(480-340)//2))
    payload=frame.tobytes()+bytes([128])*(640*480//2)
    with path.open("wb") as out:
        out.write(b"YUV4MPEG2 W640 H480 F10:1 Ip A1:1 C420jpeg\n")
        for _ in range(20):
            out.write(b"FRAME\n"+payload)


with TemporaryDirectory() as directory,sync_playwright() as p:
    folder=Path(directory)
    entry=folder/"entry.png"; exit=folder/"exit.png"; blank=folder/"blank.png"; video=folder/"pass.y4m"
    Image.new("RGB",(240,240),"white").save(blank)
    initial=p.chromium.launch(executable_path=CHROME,headless=True,args=BASE_ARGS)
    page=initial.new_page(viewport={"width":1440,"height":1000})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    # Simulate an explicit camera denial in the first context.
    page.add_init_script("""if(navigator.mediaDevices) navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Denied','NotAllowedError')}""")
    login(page,"driver")
    page.get_by_role("link",name="Bookings",exact=True).click()
    preserve_pass(page,entry)
    current=page.locator(".booking-card").filter(has=page.get_by_alt_text("QR access code"))
    label=current.locator(".record small").inner_text().split(" · ")[-1]
    ref=current.locator(".record small").inner_text().split(" · ")[1]
    page.get_by_label("Switch demo account").select_option("guard")
    expect(page.get_by_role("link",name="Gate roster",exact=True)).to_be_visible()
    page.get_by_role("link",name="Gate roster",exact=True).click()
    row=page.locator(".booking-card").filter(has_text=ref)
    expect(row.get_by_text("CONFIRMED",exact=True)).to_be_visible()
    row.get_by_role("button",name="Scan QR").click()
    row.get_by_role("button",name="Start camera").click()
    expect(row.get_by_text("Camera permission denied.",exact=False)).to_be_visible()
    row.get_by_label("Choose QR image").set_input_files(str(blank))
    expect(row.get_by_text("No readable QR found.",exact=False)).to_be_visible()
    row.get_by_label("Choose QR image").set_input_files(str(entry))
    expect(row.get_by_text("QR read. Not yet verified",exact=False)).to_be_visible()
    # Reading a QR never submits or changes a booking.
    expect(row.get_by_text("CONFIRMED",exact=True)).to_be_visible()
    expect(row.get_by_role("button",name="Check in")).to_be_disabled()
    row.get_by_role("button",name="Use OTP instead").click()
    expect(row.get_by_label("One-time code")).to_be_visible()
    assert not errors,errors
    initial.close()

    # Exercise getUserMedia and actual jsQR video-frame decoding with a fake camera.
    video_file(entry,video)
    camera=p.chromium.launch(executable_path=CHROME,headless=True,args=BASE_ARGS+[
       "--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream",
       f"--use-file-for-fake-video-capture={video}"
    ])
    context=camera.new_context(viewport={"width":1440,"height":1000},permissions=["camera"])
    context.add_init_script("""if(navigator.mediaDevices){
       const real=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
       window.__testTracks=[];
       navigator.mediaDevices.getUserMedia=async(options)=>{
          const media=await real(options);
          window.__testTracks.push(...media.getTracks());
          return media;
       }
    }""")
    page=context.new_page()
    page.on("pageerror",lambda e:errors.append(str(e)))
    login(page,"guard")
    page.get_by_role("link",name="Gate roster",exact=True).click()
    row=page.locator(".booking-card").filter(has_text=ref)
    row.get_by_role("button",name="Scan QR").click()
    row.get_by_role("button",name="Start camera").click()
    expect(row.get_by_text("QR read. Not yet verified",exact=False)).to_be_visible(timeout=20000)
    assert page.evaluate("window.__testTracks.length>0 && window.__testTracks.every(t=>t.readyState==='ended')"),"camera stream leaked"
    expect(row.get_by_text("CONFIRMED",exact=True)).to_be_visible()
    row.get_by_label("Vehicle label").fill(label)
    row.get_by_role("button",name="Check in").click()
    expect(row.get_by_text("ACTIVE",exact=True)).to_be_visible()
    page.get_by_label("Switch demo account").select_option("driver")
    expect(page.get_by_role("link",name="Bookings",exact=True)).to_be_visible()
    page.get_by_role("link",name="Bookings",exact=True).click()
    preserve_pass(page,exit)
    page.get_by_label("Switch demo account").select_option("guard")
    expect(page.get_by_role("link",name="Gate roster",exact=True)).to_be_visible()
    page.get_by_role("link",name="Gate roster",exact=True).click()
    row=page.locator(".booking-card").filter(has_text=ref)
    row.get_by_role("button",name="Scan QR").click()
    row.get_by_label("Choose QR image").set_input_files(str(entry))
    expect(row.get_by_text("another reservation or access direction",exact=False)).to_be_visible()
    row.get_by_label("Choose QR image").set_input_files(str(exit))
    expect(row.get_by_text("QR read. Not yet verified",exact=False)).to_be_visible()
    row.get_by_label("Vehicle label").fill(label)
    row.get_by_role("button",name="Check out").click()
    expect(row.get_by_text("COMPLETED",exact=True)).to_be_visible()
    expect(row.get_by_role("button",name="Scan QR")).to_have_count(0)
    assert not errors,errors
    camera.close()
print("QR browser E2E passed: denial, blank and valid image decoding, manual fallback, fake camera, track cleanup, explicit entry, wrong-purpose QR rejection and exit.")
