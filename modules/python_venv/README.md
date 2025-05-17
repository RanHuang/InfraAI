# miniconda3
* [Download](https://repo.anaconda.com/miniconda/)
* [quick-command-line-install](https://docs.anaconda.com/free/miniconda/#quick-command-line-install)
```bash
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh

mkdir -p /opt/infra/miniconda3
bash Miniconda3-latest-Linux-x86_64.sh -b -u -p  /opt/infra/miniconda3/

/opt/infra/miniconda3/bin/conda init bash
tail ~/.bashrc

source ~/.bashrc
```
* [conda-bash-completion](https://github.com/tartansandal/conda-bash-completion)
```bash
conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/conda-forge/

echo 'y' | conda install -c conda-forge conda-bash-completion jupyterlab
```
# Python3
## [pypi](https://pypi.org/)
* 设置全局pip源
```bash
pip config set global.index-url http://mirrors.aliyun.com/pypi/simple/ 
pip config set global.trusted-host mirrors.aliyun.com
cat $HOME/.config/pip/pip.conf
```
* 创建虚拟环境
```bash
# conda create env需要在线环境
conda create -n python312 python=3.12

conda activate python312
conda deactivate
```
* 远程环境
```bash
conda env list
conda activate python312

echo 'y' | conda install jupyterlab

screen -S jupyterlab
cd ~/ShallowLearning
jupyter lab --ip 0.0.0.0 --port 8889 --no-browser

# ssh端口转发
ssh -N -L 8889:192.168.3.32:8889 192.168.3.32 -v
```
# torch
## 在线安装
```bash
pip install torch torchvison
```

## 下载离线包
```bash
pip freeze > requirements.txt && cat requirements.txt

torch_version=$(cat requirements.txt | grep torch== | cut -d'=' -f1,3 | tr '=' '-') && echo $torch_version
pip_llm_download_dir=${torch_version}-whl-cp312-$(uname -m) && echo $llm_download_dir
mkdir -pv $pip_llm_download_dir

pip download -r requirements.txt -d $pip_llm_download_dir
cp requirements.txt $pip_llm_download_dir

# cp $HOME/.config/pip/pip.conf $pip_llm_download_dir
echo "Download Time:  $(date +%F' '%T)" > $pip_llm_download_dir/current_revision
echo "Recommend install command: pip install torch torchvison --no-index --find-links=$(basename $pip_llm_download_dir)/ " >> $pip_llm_download_dir/current_revision

# show package info
echo -e "\033[31m show requirements.txt \033[0m"
cat $pip_llm_download_dir/requirements.txt
# echo -e "\033[32m show requirements.txt \033[0m"
# cat $pip_llm_download_dir/pip.conf
echo -e "\033[33m show requirements.txt \033[0m"
cat $pip_llm_download_dir/current_revision

# package 
tar zcvf ${pip_llm_download_dir}.tar.gz $pip_llm_download_dir
ls -alh ${pip_llm_download_dir}.tar.gz
```
## 安装离线包
```bash
pip_llm_download_dir=torch-2.5.0-whl-cp312-x86_64
pip install -r requirements.txt  --no-index --find-links=$pip_llm_download_dir/
```
