import App_0408_patmax as App_0408   # file rename: App_0408_patmax.py (cũ import sai → crash startup)
import threading
import plc_panasonic
import requests
import serial
from INI import Ini
from datetime import datetime
import os
import cv2
import time
from tkinter import messagebox

sys = Ini('sys.ini')
sys.replace('True', 'enable_start')
COM_PLC = sys.find('PLC')

check_on_off_sfc = sys.find('on_off_sfc')
sn_link1 = sys.find('sn_link1')
sn_link2 = sys.find('sn_link2')
url_post = sys.find('url_post')
url_save_img = sys.find('url_save_img')
staff_id = sys.find('staff_id')
enable_staff_id = sys.find('enable_start')
emp_link = sys.find('emp_link')
token_link = sys.find('token_link')
job = sys.find('job')

_AOI = App_0408.App()

# requests.Session: tái dùng TCP connection cho MES — mỗi lần requests.get/post
# mới sẽ tạo connection mới (~50-100ms TCP handshake). Session keep-alive →
# tiết kiệm thời gian + giảm tải MES server.
_HTTP = requests.Session()
_HTTP_TIMEOUT = 5.0   # giây — tránh treo vô hạn nếu MES không response


def _ui(fn, *args, **kwargs):
    """Schedule `fn(*args, **kwargs)` trên Tk mainloop. Worker thread an toàn.

    Tk không thread-safe — gọi widget.configure() / messagebox.show*() từ
    worker thread có thể crash GUI. `_AOI.after(0, ...)` queue lên event
    loop chạy ở main thread."""
    try:
        _AOI.after(0, lambda: fn(*args, **kwargs))
    except Exception:
        pass

def scan_staff():
    while True:
        if _AOI.ser_motor.isOpen():
            _AOI.ser_motor.write(bytearray(b'\x01\x54\x04'))
        else:
            _AOI.ser_motor.open()
            _AOI.ser_motor.write(bytearray(b'\x01\x54\x04'))
        data = _AOI.ser_motor.readline(35)
        data_scan = str(data)[2:-5]
        value_product_id = data_scan
        if len(value_product_id) > 0:
            _AOI.ser_motor.close()
            value_staff_id = value_product_id
            if len(value_staff_id) == 8:
                data_staff_id = value_staff_id
                emp_link_staff_id = emp_link + data_staff_id
                try:
                    req_token = _HTTP.get(token_link, timeout=_HTTP_TIMEOUT)
                    token_data = req_token.json()['data']['token']
                    req_emp = _HTTP.get(emp_link_staff_id, headers={'token': token_data}, timeout=_HTTP_TIMEOUT)
                except Exception as ex:
                    _ui(_AOI.btn_nof_sfc.configure, text=f'MES error: {ex}', text_color='red')
                    return False
                if req_emp.status_code == 200:
                    _ui(_AOI.btn_nof_sfc.configure, text="Connect Successfully!", text_color="white")
                    if req_emp.json()['data'] != 'null':
                        try:
                            staff_id = req_emp.json()['data']['staffCode']
                            staff_name = req_emp.json()['data']['staffName']
                            j = req_emp.json()['data']['job']
                            jb = j.split('/')
                            print(jb)
                            jo = f"{jb[1]}/{jb[2]}/{jb[3]}"
                            time_now = datetime.now().strftime("%d/%m/%Y")
                            date_job = datetime.strptime(jo, "%d/%m/%Y")
                            date_now = datetime.strptime(time_now, "%d/%m/%Y")
                            if date_job <= date_now:
                                _ui(messagebox.showwarning, "Cảnh báo", f"Mã nhân viên {staff_id} đã hết hạn")
                                sys.replace('True', 'enable_start')
                                _AOI.ser_motor.close()
                                return False
                            else:
                                _ui(_AOI.btn_name_staffid.configure, text="Date: " + str(jo))
                                _ui(_AOI.lbl_name_staffid.configure, text='Employee ID: ' + staff_id)
                                sys.replace(staff_id, 'staff_id')
                                sys.replace(jo, 'job')
                                sys.replace('False', 'enable_start')
                                _AOI.ser_motor.close()
                                return True
                        except Exception:
                                _ui(messagebox.showwarning, "Cảnh báo", f"Mã nhân viên {data_staff_id} không tồn tại")
                                sys.replace('True', 'enable_start')
                                _AOI.ser_motor.close()
                                return False
            else:
                _ui(_AOI.btn_name_staffid.configure, text="You not Employee!", text_color="red")
            
def scan_material_screws():
    name_material = sys.find("name_material")
    name_material = name_material.replace(" ", "")
    name_material = name_material.split(",")
    try:
        with open('check_material.ini', 'r') as _f:
            same_material = _f.readlines()
    except FileNotFoundError:
        same_material = []
    sys.replace('False', 're_scan_material')

    while True:
        if _AOI.ser_motor.isOpen():
            _AOI.ser_motor.write(bytearray(b'\x01\x54\x04'))
        else:
            _AOI.ser_motor.open()
            _AOI.ser_motor.write(bytearray(b'\x01\x54\x04'))
        data = _AOI.ser_motor.readline(100)
        data_scan = str(data)[2:-1]
        print(data_scan)
        for x in name_material:
            if len(data_scan) > 0:
                for same in same_material:
                    same = same.strip()
                    if data_scan == same:
                        _ui(_AOI.btn_nof.configure, text='Same material')
                        _AOI.ser_motor.close()
                        return
                if x in data_scan:
                    try:
                        a = data_scan.split(",")
                        if a[2][0] == "Q":
                            print(a[2][2:])
                            cv_ok = float(a[2][2:])
                            nb = int(cv_ok)
                            _ui(_AOI.btn_remainning_screws.configure, text=str(nb))
                            _ui(_AOI.btn_quantity_screws.configure, text=str(nb))
                            sys.replace(str(nb), 'remainning_screws')
                            sys.replace(str(nb), 'quantity_screws')
                            new_data = data_scan.replace(';', ',')
                            sys.replace(str(new_data), 'url_material')
                            _ui(_AOI.btn_nof.configure, text='')
                            _AOI.ser_motor.close()
                            sys.replace('True', 're_scan_material')
                            with open('check_material.ini', 'a') as f:
                                f.write("\n" + str(data_scan))
                            return True

                    except Exception:
                        _ui(_AOI.btn_nof.configure, text="không tìm thấy số lượng Screws!", text_color="red")
                else:
                    _ui(_AOI.btn_nof.configure, text="Sai mã Screws!, vui lòng quét lại", text_color="red")
                
def post_data():
    try:
        url_material = sys.find('url_material')
        staff_id = sys.find('staff_id')
        time_now = datetime.now()
        text_file = time_now.strftime("%Y%m%d")
        path_file_seve = '//10.222.48.222/SensorAOI/OPLEU-ASSEACTUAL/' + text_file
        if not os.path.exists(path_file_seve):
            os.makedirs(path_file_seve)

        value_product_replace = value_product.replace(':', '_')
        text_time = time_now.strftime("_%Y.%m.%d %H.%M.%S_")
        img_print_RGB = cv2.cvtColor(_AOI.img, cv2.COLOR_BGR2RGB)
        verdict = "Passed" if _AOI.result == 1 else "Failed"
        result_str = "PASS" if _AOI.result == 1 else "FAIL"
        cv2.imwrite(url_save_img + str(text_file) + "/" + str(value_product_replace) + str(text_time) + verdict + ".png", img_print_RGB)
        data_post = {
            "sn": value_product,
            "torque1": moment1,
            "torque2": moment2,
            "torque3": moment3,
            "keypart": value_motor,
            "stationName": "OPLEU-ASSEACTUAL",
            "empNo": staff_id,
            "result": result_str,
            "material1": url_material,
        }
        req_post = _HTTP.post(url_post, json=data_post, timeout=_HTTP_TIMEOUT)
        if '200' in req_post.text:
            _ui(_AOI.btn_nof_sfc.configure, text='Sucessfully post data', text_color='white')
        else:
            _ui(_AOI.btn_nof_sfc.configure, text=f'Fail {req_post.text}', text_color='red')
    except Exception as ex:
        _ui(_AOI.btn_nof.configure, text='Error post data: ' + str(ex))

def _scan_motor_and_product(ser_camera, expect_len=29):
    """Quét QR product (camera scanner) + barcode motor cùng lúc.
    Trả (value_product_id, data_mor). Đóng port khi xong."""
    if ser_camera.isOpen():
        ser_camera.write(bytearray(b'\x02\xF4\x03'))
    else:
        ser_camera.open()
        ser_camera.write(bytearray(b'\x02\xF4\x03'))

    if _AOI.ser_motor.isOpen():
        _AOI.ser_motor.write(bytearray(b'\x01\x54\x04'))
    else:
        _AOI.ser_motor.open()
        _AOI.ser_motor.write(bytearray(b'\x01\x54\x04'))

    data_product = ser_camera.readline(expect_len)
    data_scan_product = str(data_product)[2:expect_len + 2]
    value_product_id = data_scan_product

    data_mor = _AOI.ser_motor.readline(35)
    data_mor = str(data_mor)[2:-5]
    return value_product_id, data_mor


def _read_moments():
    """Đọc 3 thanh ghi moment D6000-D6002 trong 1 lệnh thay vì 3 lệnh.
    Trả tuple (m1, m2, m3) đã chia 1000."""
    mb = plc_panasonic.read_multi_data_panasonic(COM_PLC, 9600, 'D6000', 3)
    if not mb or len(mb) < 3:
        raise RuntimeError('PLC moment read fail')
    return mb[0] / 1000, mb[1] / 1000, mb[2] / 1000


def main():
    global value_motor, value_product, moment1, moment2, moment3

    while True:
        try:
            on_off_material = sys.find('Material')
            re_screws = int(sys.find('remainning_screws'))
            enable_staff_id = sys.find('enable_start')
            check_on_off_sfc = sys.find('on_off_sfc')
            product_sp1 = sys.find('product_sample1')
            product_sp2 = sys.find('product_sample2')
            product_sp3 = sys.find('product_sample3')
            if enable_staff_id == True:
                _ui(_AOI.btn_name_staffid.configure, text='Scan Employee', text_color='red')
                scan_staff()
                _ui(_AOI.btn_name_staffid.configure, text_color='white')

            if on_off_material == True:
                if re_screws <= 0:
                    _ui(_AOI.btn_nof.configure, text='Hết liệu Screws!', text_color='red')
                    scan_material_screws()

            # ── PLC batch reads ──────────────────────────────────────
            # OLD: 7 single reads × ~500ms (open/close DLL mỗi lần) = ~3.5s/iter
            # NEW: 4 batched reads × ~50ms (persistent connection) = ~0.2s/iter
            #   b1 = D17800-D17803  (start AOI L/R triggers)
            #   b2 = D17890-D17893  (scan triggers L/R)
            #   b3 = D18890-D18899  (scan test + emergency stop)
            #   v_18803            = D18803  (AOI test trigger — single)
            b1 = plc_panasonic.read_multi_data_panasonic(COM_PLC, 9600, 'D17800', 4)
            b2 = plc_panasonic.read_multi_data_panasonic(COM_PLC, 9600, 'D17890', 4)
            b3 = plc_panasonic.read_multi_data_panasonic(COM_PLC, 9600, 'D18890', 10)
            v_18803 = plc_panasonic.read_data_panasonic(COM_PLC, 9600, 'D18803')

            startrightPLC       = str(b1[0]) if b1 else None  # D17800
            startleftPLC        = str(b1[3]) if b1 else None  # D17803
            read_plc_scan_right = str(b2[0]) if b2 else None  # D17890
            read_plc_scan_left  = str(b2[3]) if b2 else None  # D17893
            read_plc_scan_test  = str(b3[0]) if b3 else None  # D18890
            emr_stop            = str(b3[9]) if b3 else None  # D18899
            read_plc_aoi_test   = v_18803                      # D18803

            if enable_staff_id == False:
                if read_plc_scan_right == '1':
                    sys.replace('False', 'Test_sample')
                    print('__da nhan tin hieu start Scan phai__')
                    _ui(_AOI.btn_product_id.configure, text='')
                    _ui(_AOI.btn_motor_id.configure, text='')
                    _ui(_AOI.btn_nof.configure, text='')
                    _ui(_AOI.btn_nof_sfc.configure, text='')
                    _ui(_AOI.lbl_L_R.configure, text='RIGHT')
                    _ui(_AOI.canvas_R.delete, 'all')

                    if check_on_off_sfc == True:
                        value_product_id, data_mor = _scan_motor_and_product(_AOI.ser_R)

                        if len(value_product_id) == 29:
                            _ui(_AOI.btn_product_id.configure, text=value_product_id, text_color='white')
                            if len(data_mor) >= 25 and data_mor[0] == 'P':
                                _AOI.ser_R.close()
                                _AOI.ser_motor.close()
                                value_product = value_product_id
                                value_motor = data_mor
                                _ui(_AOI.btn_motor_id.configure, text=value_motor, text_color='white')
                                motor_link = sn_link1 + value_product + "&part_no=" + value_motor + sn_link2
                                try:
                                    req_motor_link = _HTTP.get(motor_link, timeout=_HTTP_TIMEOUT)
                                except Exception as ex:
                                    _ui(_AOI.btn_nof_sfc.configure, text=f'MES err: {ex}', text_color='red')
                                    req_motor_link = None
                                if req_motor_link is not None:
                                    if req_motor_link.text == '0':
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17892', 1)
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17890', 0)
                                    else:
                                        _ui(_AOI.btn_nof_sfc.configure, text=str(req_motor_link.text), text_color='red')
                    else:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17892', 1)
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17890', 0)

                if startrightPLC == '1':
                    print('__da nhan tin hieu start AOI phai__')
                    try:
                        moment1, moment2, moment3 = _read_moments()
                    except Exception:
                        print('loi moment')

                    _AOI.display_canvas_R(moment1, moment2, moment3)
                    if _AOI.result == 1:
                        if check_on_off_sfc == True:
                            post_data()
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17810', 1)
                    else:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17810', 1)
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17820', 2)
                        if check_on_off_sfc == True:
                            post_data()
                        if _AOI.Lock_QC():
                            plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17820', 1)
                    if on_off_material == True:
                        re_screws = re_screws - 3
                        sys.replace(str(re_screws), 'remainning_screws')
                        _ui(_AOI.btn_remainning_screws.configure, text=str(re_screws))

                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17892', 0)
                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17800', 0)

                if read_plc_scan_left == '1':
                    sys.replace('False', 'Test_sample')
                    print('__da nhan tin hieu start Scan trai')
                    _ui(_AOI.lbl_L_R.configure, text='LEFT')
                    _ui(_AOI.btn_nof.configure, text='')
                    _ui(_AOI.btn_nof_sfc.configure, text='')
                    _ui(_AOI.canvas_L.delete, 'all')
                    if check_on_off_sfc == True:
                        value_product_id, data_mor = _scan_motor_and_product(_AOI.ser_L)

                        if len(value_product_id) == 29:
                            _ui(_AOI.btn_product_id.configure, text=value_product_id, text_color='white')
                            if len(data_mor) >= 25 and data_mor[0] == 'P':
                                _AOI.ser_L.close()
                                _AOI.ser_motor.close()
                                value_product = value_product_id
                                value_motor = data_mor
                                _ui(_AOI.btn_motor_id.configure, text=value_motor, text_color='white')
                                motor_link = sn_link1 + value_product + "&part_no=" + value_motor + sn_link2
                                try:
                                    req_motor_link = _HTTP.get(motor_link, timeout=_HTTP_TIMEOUT)
                                except Exception as ex:
                                    _ui(_AOI.btn_nof_sfc.configure, text=f'MES err: {ex}', text_color='red')
                                    req_motor_link = None
                                if req_motor_link is not None:
                                    if req_motor_link.text == '0':
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17895', 1)
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17893', 0)
                                    else:
                                        _ui(_AOI.btn_nof_sfc.configure, text=str(req_motor_link.text), text_color='red')
                    else:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17895', 1)
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17893', 0)

                if startleftPLC == '1':
                    print('__da nhan tin hieu start AOI trai')
                    try:
                        moment1, moment2, moment3 = _read_moments()
                    except Exception:
                        print('loi moment')

                    _AOI.display_canvas_L(moment1, moment2, moment3)
                    if _AOI.result == 1:
                        if check_on_off_sfc == True:
                            post_data()
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17810', 1)
                    else:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17810', 1)
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17820', 2)
                        if check_on_off_sfc == True:
                            post_data()
                        if _AOI.Lock_QC():
                            plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17820', 1)
                    if on_off_material == True:
                        re_screws = re_screws - 3
                        sys.replace(str(re_screws), 'remainning_screws')
                        _ui(_AOI.btn_remainning_screws.configure, text=str(re_screws))

                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17895', 0)
                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17803', 0)

                if read_plc_scan_test == '1':
                    sys.replace('False', 'Test_sample')
                    _ui(_AOI.lbl_L_R.configure, text='TEST SAMPLE')
                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18891', 0)
                    if check_on_off_sfc == True:
                        value_product_id, data_mor = _scan_motor_and_product(_AOI.ser_R)

                        if len(value_product_id) == 29:
                            _ui(_AOI.btn_product_id.configure, text=value_product_id, text_color='white')
                            if value_product_id == product_sp1 or value_product_id == product_sp2 or value_product_id == product_sp3:
                                sys.replace('True', 'Test_sample')
                            if len(data_mor) >= 25 and data_mor[0] == 'P':
                                _AOI.ser_R.close()
                                _AOI.ser_motor.close()
                                value_product = value_product_id
                                value_motor = data_mor
                                _ui(_AOI.btn_motor_id.configure, text=value_motor, text_color='white')
                                motor_link = sn_link1 + value_product + "&part_no=" + value_motor + sn_link2
                                try:
                                    req_motor_link = _HTTP.get(motor_link, timeout=_HTTP_TIMEOUT)
                                except Exception as ex:
                                    _ui(_AOI.btn_nof_sfc.configure, text=f'MES err: {ex}', text_color='red')
                                    req_motor_link = None
                                if req_motor_link is not None:
                                    if req_motor_link.text == '0':
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18891', 1)
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18890', 0)
                                    else:
                                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18892', 1)
                                        _ui(_AOI.btn_nof_sfc.configure, text=str(req_motor_link.text), text_color='red')
                    else:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18891', 1)

                if read_plc_aoi_test == '1':
                    moment1 = 0.5
                    moment2 = 0.5
                    moment3 = 0.5
                    _AOI.display_canvas_T(moment1, moment2, moment3)
                    if _AOI.result == 1:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18810', 1)
                        if check_on_off_sfc == True:
                            post_data()
                    else:
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18810', 2)
                        plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17820', 2)
                        if check_on_off_sfc == True:
                            post_data()
                        if _AOI.Lock_QC():
                            plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D17820', 1)
                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18891', 0)
                    plc_panasonic.write_data_panasonic(COM_PLC, 9600, 'D18803', 0)

        except Exception as ex:
            _ui(_AOI.btn_nof.configure, text='Error main: ' + str(ex))
            for _ser in (_AOI.ser_L, _AOI.ser_R, _AOI.ser_motor):
                try: _ser.close()
                except Exception: pass

if __name__ == '__main__':
    r1 = threading.Thread(daemon= True, target= main)
    r1.start()
    _AOI.mainloop()