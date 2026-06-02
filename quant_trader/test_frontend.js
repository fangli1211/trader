// 测试前端JS语法
const fs = require('fs');

const html = fs.readFileSync('/Users/fangli/.openclaw/workspace/quant_trader/web/index.html', 'utf-8');

// 提取script内容
const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/);
if (!scriptMatch) {
    console.log('❌ 没有找到script标签');
    process.exit(1);
}

const jsCode = scriptMatch[1];
console.log('JS代码长度:', jsCode.length, '字符');

// 检查大括号平衡
const openBraces = (jsCode.match(/{/g) || []).length;
const closeBraces = (jsCode.match(/}/g) || []).length;
console.log(`大括号: 开 ${openBraces}, 闭 ${closeBraces}, 平衡: ${openBraces === closeBraces}`);

// 检查圆括号平衡
const openParens = (jsCode.match(/\(/g) || []).length;
const closeParens = (jsCode.match(/\)/g) || []).length;
console.log(`圆括号: 开 ${openParens}, 闭 ${closeParens}, 平衡: ${openParens === closeParens}`);

// 检查分号
const semicolons = (jsCode.match(/;/g) || []).length;
console.log(`分号数量: ${semicolons}`);

// 检查是否有明显的语法错误
const functions = jsCode.match(/function\s+\w+/g) || [];
console.log('\n定义的函数:');
functions.forEach(f => console.log('  - ' + f));

// 检查showToast是否定义
if (jsCode.includes('function showToast')) {
    console.log('\n✅ showToast 函数已定义');
} else {
    console.log('\n❌ showToast 函数未定义');
}

// 检查是否有未闭合的模板字符串
const backticks = (jsCode.match(/`/g) || []).length;
console.log(`模板字符串: ${backticks} 个反引号, ${backticks % 2 === 0 ? '✅ 平衡' : '❌ 不平衡'}`);

// 检查HTML结构
const pages = html.match(/id="(\w+)Page"/g) || [];
console.log('\n页面定义:');
pages.forEach(p => console.log('  - ' + p));

console.log('\n✅ 前端JS语法检查完成');
