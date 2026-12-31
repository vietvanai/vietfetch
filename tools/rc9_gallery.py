"""Validate native RC10 screenshot sets and build a portable, offline viewer."""
import json
import re
import shutil
from pathlib import Path

NAMES = {
    'RelinkManager': 'Các lượt cần khôi phục',
    'RelinkDuplicate': 'Liên kết trùng · Khôi phục lượt cũ',
    'RelinkInput': 'Bước 1 · Dán liên kết gốc',
    'RelinkPreview': 'Bước 2 · Chọn tệp cần khôi phục',
    'RelinkDone': 'Bước 3 · Kiểm tra các lượt đã khôi phục',
}
OTHER = {
    'RecoverySignIn': 'YouTube yêu cầu xác minh',
    'RecoveryNetwork': 'Kết nối bị gián đoạn',
    'RecoveryLimit': 'Không có mức chất lượng phù hợp',
    'RecheckBlocked': 'Kiểm tra lại · Nguồn vẫn bị giới hạn',
    'RecheckReady': 'Kiểm tra lại · Sẵn sàng tải lại',
    'YouTubeWaiting': 'Tiện ích · Dừng chờ',
    'YouTubeStopped': 'Tiện ích · Đã dừng chờ',
    'YouTubeActual': 'Kết quả thử tải YouTube thật',
    'Queue': 'Hàng đợi', 'Manager': 'Quản lý tải xuống', 'MediaSite': 'Tệp trên trang',
    'Add': 'Thêm lượt tải', 'Duplicate': 'Trùng liên kết', 'Welcome': 'Chào mừng',
    'Complete': 'Hoàn tất', 'History': 'Lịch sử', 'Mini': 'Cửa sổ nhỏ', 'List': 'Danh sách',
    'VideoBudget': 'Gợi ý dung lượng', 'VideoCompare': 'So sánh chất lượng',
    'VideoNetwork': 'Lỗi kết nối', 'VideoRestricted': 'Video giới hạn người xem',
    'VideoUnknown': 'Chưa rõ dung lượng', 'VideoWait': 'Chờ kiểm tra',
    'VideoUnavailable': 'Video không khả dụng', 'VideoSelected': 'Xác nhận chất lượng',
    'SignIn': 'Xác minh trên YouTube', 'Quality': 'Chất lượng video',
    'Selection': 'Chọn nhiều tệp', 'Segments': 'Tiến độ từng phần', 'Compact': 'Thu gọn',
    'Workers': 'Tốc độ từng luồng', 'Columns': 'Cột hiển thị', 'Handoff': 'Trình duyệt',
    'Review': 'Xác nhận lượt tải', 'Statistics': 'Thống kê', 'Diagnostics': 'Chẩn đoán',
    'Speed-day': 'Tốc độ theo ngày', 'Speed-week': 'Tốc độ theo tuần', 'Speed-month': 'Tốc độ theo tháng',
    'YouTube720': 'Ghi nhớ 720p', 'YouTubeReview': 'Xác nhận liên kết YouTube',
    'YouTubeBudget': 'Gợi ý 480p trên trình duyệt', 'YouTubeFormats': 'Dung lượng theo chất lượng',
    'YouTubeSignIn': 'Cảnh báo xác minh', 'YouTubeButton': 'Nút tải trong trình phát',
    'YouTubeQuality': 'Menu chất lượng', 'YouTubeExtension': 'Tiện ích trình duyệt',
    'YouTubeFallback': 'Nút tải dự phòng', 'YouTubeLive': 'Nút tải trên YouTube thật',
    'YouTubeLiveQuality': 'Menu trên YouTube thật',
}
PLATFORMS = {'windows-2022':'Windows x64', 'macos-26':'macOS 26 · Apple Silicon',
             'macos-26-intel':'macOS 26 · Intel', 'macos-15':'macOS 15 · Apple Silicon',
             'macos-15-intel':'macOS 15 · Intel'}
ROOT = Path(__file__).resolve().parents[1]

def main():
    from PIL import Image
    output = ROOT/'album'
    output.mkdir(exist_ok=False)
    records = []
    for label, system in PLATFORMS.items():
        sources = [ROOT/'captures'/('VietFetch-'+part+'-'+label) for part in ('screens','video')]
        if not sources[0].is_dir() and label.startswith('macos-15'):
            continue
        dest = output/label
        dest.mkdir()
        found = set()
        for folder in sources:
            for path in sorted(folder.glob('*.png')):
                if not re.fullmatch(r'VietFetch-[a-zA-Z0-9-]+\.png',path.name):
                    continue
                code = re.sub(r'^VietFetch-(Win-|Mac-)?','',path.stem)
                name = code.removesuffix('-Dark')
                if code in found:
                    continue
                with Image.open(path) as img:
                    img.load()
                    if name=='YouTubeLiveQuality' and img.height<100:
                        continue
                    if img.format!='PNG' or min(img.size)<30:
                        raise ValueError(path.name)
                    if max(b-a for a,b in img.convert('RGB').getextrema())<6:
                        raise ValueError('Blank '+path.name)
                found.add(code)
                shutil.copyfile(path,dest/path.name)
                title = NAMES.get(name) or OTHER.get(name) or name.replace('Setup','Kết nối ')
                mode = 'Tối' if code.endswith('-Dark') else ('Sáng' if folder==sources[0] else '')
                group = 'new' if name in NAMES else 'other'
                if name == 'YouTubeActual':
                    group = 'live'
                records.append(dict(os=system, path=label+'/'+path.name, name=title, mode=mode,
                                    order=list(NAMES).index(name) if name in NAMES else len(NAMES),
                                    group=group, real=group=='live' or name.startswith('YouTubeLive')))
        required = {name+s for name in NAMES for s in ('','-Dark')}
        required.update(['YouTubeWaiting','YouTubeStopped'])
        if not required <= found:
            raise RuntimeError(f'{label} missing {sorted(required-found)}')
        print('RC10_SCREENS', label, len(found), 'live_monitor', 'YouTubeActual' in found)
    records.sort(key=lambda r: (r['group']=='other', r['group']=='live', r['order'], r['name'], r['os'], r['mode']))
    template=(ROOT/'tools/rc9_gallery.html').read_text(encoding='utf-8')
    page=template.replace('/*IMAGE_LIST*/[]',json.dumps(records,ensure_ascii=False))
    assert all((output/r['path']).is_file() for r in records)
    (output/'Xem-anh.html').write_text(page,encoding='utf-8')
    shutil.copyfile(ROOT/'docs/RC10.md',output/'Huong-dan-RC10.md')
    print('RC10_GALLERY',len(records),'new',sum(r['group']=='new' for r in records),
          'actual',sum(r['group']=='live' for r in records))

if __name__=='__main__':
    main()
