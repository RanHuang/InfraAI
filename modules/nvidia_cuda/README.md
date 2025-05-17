# Cuda (include nvidia driver)
```bash
sudo bash cuda_12.4.1_550.54.15_linux.run --silent --toolkit  --override

ls -alh /usr/local/cuda
```
- `--silent`: 这个选项使得安装过程在无交互模式下运行，也就是说，安装过程中不会有任何提示或者问题需要你手动回答。
- `--toolkit`: 这个选项表示你只想安装 CUDA Toolkit，不包括驱动程序和示例。如果你想安装全部内容，可以省略这个选项。
- `--override`: 这个选项表示你想忽略所有的兼容性检查。
```bash
cat /usr/local/cloud-monitor-agent/config.yaml | grep -i gpu
```
# NVIDIA Driver
```bash
# driver
## 安装NVIDIA显卡驱动前需要禁止系统自带显卡驱动nouveau
cat << EOF | sudo tee /etc/modprobe.d/blacklist-nouveau.conf
blacklist nouveau
options nouveau modeset=0
EOF
cat /etc/modprobe.d/blacklist-nouveau.conf
## 安装驱动
sudo bash NVIDIA-Linux-x86_64-550.144.03.run -no-x-check -no-nouveau-check -no-opengl-files --silent
nvidia-smi

# cuda
sudo bash cuda_12.4.1_550.54.15_linux.run --silent --override --toolkit
export PATH='/usr/local/cuda/bin':$PATH
nvcc --version
```