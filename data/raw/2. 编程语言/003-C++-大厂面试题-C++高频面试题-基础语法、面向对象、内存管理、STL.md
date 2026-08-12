# C++｜大厂面试题｜C++高频面试题｜基础语法、面向对象、内存管理、STL

Source: https://notes.kamacoder.com/cpp

[![C++示意图](https://file1.kamacoder.com/i/web/2026-03-02_19-14-37.jpg)](https://programmercarl.com/xunlian/kamac.html)

目前，最强八股文第七版，C++ 方向已经按照模块化方式完成整理，内容覆盖非常全面。

[C++学习路线：2026年最全C++从入门到大厂Offer](https://notes.kamacoder.com/cpp/cpp-learning-roadmap.html)

[C++面试题系列大优化公告：50+篇全部重写、配图、面试场景化](https://notes.kamacoder.com/cpp/cpp-interview-optimization-announcement.html)

**基础与语法**

从 C++ 的三大特性，到指针/引用、struct/class、static/const、extern C、volatile、inline、auto/decltype、sizeof/strlen、类型转换等基础知识点，帮助你把最容易被问、最容易混淆的基础问题彻底理清。

**面向对象**

围绕构造函数、析构函数、重载/重写、多态、虚函数、纯虚函数、虚函数表、多重继承、菱形继承、深浅拷贝、this 指针、单例模式等经典面试题展开，覆盖 C++ OOP 的核心考点。

**内存管理**

从堆和栈，到 new/malloc、free/delete、placement new、内存泄漏、野指针、越界、碎片、溢出等问题，都是 C++ 面试中绕不开的重点。

**智能指针**

智能指针为什么出现、底层原理是什么、线程安全性如何，这些问题不只是“会用”，更要求你能讲清楚设计思想。

**C++11 与现代 C++**

包括左值/右值引用、移动语义、完美转发、std::move、std::forward、lambda、RAII、异常处理、协程等内容，基本覆盖现代 C++ 面试的核心高频点。

**STL 与容器**

容器原理、allocator、迭代器失效、vector 扩容、rehash 机制、map 与 unordered\_map 的区别、底层结构实现等，都是实际面试中非常容易追问的部分。

**并发与 I/O**

像互斥锁、自旋锁、select、poll、epoll 等问题，在后端、服务端、Linux 方向面试中几乎属于常客。

这不是一份“看起来很多”的目录，

而是一份真正围绕 面试高频 + 原理深度 + 表达能力 打磨出来的内容集合。

## [#](#基础与语法) 基础与语法

-   [介绍c++一下三大特性](https://notes.kamacoder.com/cpp/cpp-three-features.html)
-   [指针和引用的区别](https://notes.kamacoder.com/cpp/pointer-vs-reference.html)
-   [结构体和类的区别](https://notes.kamacoder.com/cpp/struct-vs-class.html)
-   [结构体与联合体的区别](https://notes.kamacoder.com/cpp/struct-vs-union.html)
-   [static关键字和const关键字的作用](https://notes.kamacoder.com/cpp/static-vs-const.html)
-   [extern C的作用](https://notes.kamacoder.com/cpp/extern-c.html)
-   [volatile关键字的作用](https://notes.kamacoder.com/cpp/volatile-keyword.html)
-   [inline函数与宏的区别与优劣](https://notes.kamacoder.com/cpp/inline-vs-macro.html)
-   [auto和decltype的区别](https://notes.kamacoder.com/cpp/auto-vs-decltype.html)
-   [sizeof和strlen的区别](https://notes.kamacoder.com/cpp/sizeof-vs-strlen.html)
-   [浮点数比较方法](https://notes.kamacoder.com/cpp/float-comparison.html)
-   [静态局部变量，全局变量，局部变量的特点，以及使用场景](https://notes.kamacoder.com/cpp/variable-scopes.html)
-   [C++中四种类型转换](https://notes.kamacoder.com/cpp/cpp-type-casting.html)

## [#](#面向对象) 面向对象

-   [C++构造函数有几种，分别什么作用？](https://notes.kamacoder.com/cpp/constructors.html)
-   [什么是构造函数和析构函数？构造函数和析构函数可以是虚函数吗？为什么？](https://notes.kamacoder.com/cpp/constructor-destructor-virtual.html)
-   [C++的重载和重写，以及它们的区别和实现方式](https://notes.kamacoder.com/cpp/overload-vs-override.html)
-   [C++怎么实现多态](https://notes.kamacoder.com/cpp/polymorphism.html)
-   [C++中的虚函数和纯虚函数有什么区别？](https://notes.kamacoder.com/cpp/virtual-vs-pure-virtual.html)
-   [虚函数怎么实现的？](https://notes.kamacoder.com/cpp/virtual-function-implementation.html)
-   [多重继承的优缺点及菱形继承问题](https://notes.kamacoder.com/cpp/multiple-inheritance.html)
-   [如何禁止一个类被继承](https://notes.kamacoder.com/cpp/prevent-class-inheritance.html)
-   [深拷贝和浅拷贝的区别？](https://notes.kamacoder.com/cpp/deep-vs-shallow-copy.html)
-   [this指针的原理](https://notes.kamacoder.com/cpp/this-pointer.html)
-   [C++如何实现一个单例模式？](https://notes.kamacoder.com/cpp/singleton-pattern.html)

## [#](#内存管理) 内存管理

-   [C++内存分区，堆和栈的区别](https://notes.kamacoder.com/cpp/heap-vs-stack.html)
-   [new和melloc的区别是什么？](https://notes.kamacoder.com/cpp/new-vs-malloc.html)
-   [free和delete区别的是什么？](https://notes.kamacoder.com/cpp/free-vs-delete.html)
-   [placement new的作用](https://notes.kamacoder.com/cpp/placement-new.html)
-   [什么是内存泄漏？什么是野指针？什么是内存越界？如何避免？](https://notes.kamacoder.com/cpp/memory-issues.html)
-   [内存碎片与内存溢出](https://notes.kamacoder.com/cpp/memory-fragmentation-overflow.html)
-   [如何避免内存碎片](https://notes.kamacoder.com/cpp/avoid-memory-fragmentation.html)

## [#](#智能指针) 智能指针

-   [什么是智能指针，C++中有哪几种智能指针](https://notes.kamacoder.com/cpp/smart-pointers.html)
-   [智能指针的实现原理是什么？](https://notes.kamacoder.com/cpp/smart-pointer-implementation.html)
-   [C++11中的智能指针线程安全性](https://notes.kamacoder.com/cpp/smart-pointer-thread-safety.html)

## [#](#c-11-与现代-c) C++11 与现代 C++

-   [C++11中的新特性有哪些](https://notes.kamacoder.com/cpp/cpp11-new-features.html)
-   [C++11中的多线程编程](https://notes.kamacoder.com/cpp/cpp11-multithreading.html)
-   [左值引用和右值引用的区别](https://notes.kamacoder.com/cpp/lvalue-vs-rvalue-reference.html)
-   [移动语义有什么作用，原理是什么](https://notes.kamacoder.com/cpp/move-semantics.html)
-   [完美转发的作用及实现](https://notes.kamacoder.com/cpp/perfect-forwarding.html)
-   [说一下c++中stdmove与stdforward的区别](https://notes.kamacoder.com/cpp/stdmove-vs-stdforward.html)
-   [说一下lambda函数](https://notes.kamacoder.com/cpp/lambda-functions.html)
-   [仿函数与lambda性能对比](https://notes.kamacoder.com/cpp/functor-lambda-performance.html)
-   [C++中的RAII机制](https://notes.kamacoder.com/cpp/raii-mechanism.html)
-   [C++中的异常处理机制](https://notes.kamacoder.com/cpp/exception-handling.html)
-   [C++中的协程概念及实现](https://notes.kamacoder.com/cpp/coroutines.html)

## [#](#stl-与容器) STL 与容器

-   [STL容器了解哪些](https://notes.kamacoder.com/cpp/stl-containers.html)
-   [STL中allocator的作用](https://notes.kamacoder.com/cpp/stl-allocator.html)
-   [STL中迭代器失效的场景](https://notes.kamacoder.com/cpp/iterator-invalidation.html)
-   [c++的map和unordered\_map有什么区别和实现原理](https://notes.kamacoder.com/cpp/map-vs-unordered-map.html)
-   [map,deque,list的底层实现原理](https://notes.kamacoder.com/cpp/stl-container-implementation.html)
-   [unordered\_map的rehash机制](https://notes.kamacoder.com/cpp/unordered-map-rehash.html)
-   [vector底层原理和扩容过程](https://notes.kamacoder.com/cpp/vector-internals.html)
-   [push\_back()和emplace\_back()的区别](https://notes.kamacoder.com/cpp/pushback-vs-emplaceback.html)

## [#](#并发与-i-o) 并发与 I/O

-   [互斥锁与自旋锁](https://notes.kamacoder.com/cpp/mutex-vs-spinlock.html)
-   [说一下select，poll和epoll](https://notes.kamacoder.com/cpp/select-poll-epoll.html)
